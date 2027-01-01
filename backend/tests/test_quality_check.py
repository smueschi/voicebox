"""Whisper quality check: word comparison and retry with another seed."""
import numpy as np
import pytest

from backend.utils import quality_check as qc
from backend.utils import text_prep
from backend.utils.chunked_tts import QUALITY_RETRY_SEED_STEP, generate_chunked

SAMPLE_RATE = 1000


@pytest.fixture(autouse=True)
def _dictionary(monkeypatch):
    rules = text_prep.DEFAULT_DICTIONARY + "nextrova.ch => Nekst-rova punkt Zeh Ha\nNextrova => Nekst-rova\n"
    monkeypatch.setattr(text_prep, "load_dictionary_text", lambda: rules)
    monkeypatch.setattr(text_prep, "load_settings", lambda: {"enabled": True})


def test_written_and_spoken_forms_compare_equal():
    sent = text_prep.prepare_text("Ein ETF mit 0,2 % kostet bei CHF 10'000 nur 20 Franken. Mehr auf nextrova.ch.", "de")
    heard = "Ein ETF mit 0,2% kostet bei 10.000 Franken nur 20 Franken. Mehr auf nextrova.ch."
    assert qc.word_errors(qc.normalize_words(sent, "de"), qc.normalize_words(heard, "de")) == 0


def test_dictionary_ignores_whisper_capitalisation():
    sent = text_prep.prepare_text("Mehr auf nextrova.ch.", "de")
    assert qc.normalize_words("Mehr auf Nextrova.ch.", "de") == qc.normalize_words(sent, "de")


def _errors(text, heard, language="en"):
    sent = text_prep.prepare_text(text, language)
    return qc.word_errors(qc.normalize_words(sent, language), qc.normalize_words(heard, language))


@pytest.mark.parametrize("text, heard", [
    # Pairs from real recordings
    ("It goes off at 9 PM,", "It goes off at 9 p.m."),
    ("It goes off at 4 PM,", "It goes off at 4pm."),
    ("It goes off at 3:30 AM,", "it goes off at 3.30 a.m."),
    ("and should be back at 2:30 PM.", "and should be back at 2.30pm."),
    ("due in twenty twenty-six for all", "due in 2026 for all"),
    ("set in twenty eighteen.", "set in 2018."),
    ("since nineteen ninety-nine", "since 1999"),
    ("of every hundred pesos", "of every 100 pesos"),
    ("on January 5th", "on January fifth"),
    ("It costs 2026 pesos", "It costs 2026 pesos"),
])
def test_english_spelling_variants_are_not_errors(text, heard):
    assert _errors(text, heard) == 0


def test_german_time_variants_are_not_errors():
    assert _errors("Beginn um 18:30 Uhr.", "Beginn um 18.30 Uhr.", "de") == 0


@pytest.mark.parametrize("text, heard, errors", [
    ("It goes off at 8:30 PM,", "It goes off.", 4),
    ("It goes off at 9 PM,", "It goes off at 9 a.m.", 1),
    ("back at 9 PM.", "back at back at back at 9 p.m.", 4),
    ("due in twenty twenty-six", "due in 2035", 2),
    ("twenty-one thousand pesos", "20,000 pesos", 1),
])
def test_real_english_errors_still_count(text, heard, errors):
    assert _errors(text, heard) == errors


def test_word_errors_counts_missing_and_extra_words():
    ref = "das ist ein kurzer test".split()
    assert qc.word_errors(ref, "das ist kurzer test".split()) == 1
    assert qc.word_errors(ref, "das ist ein kurzer test test test".split()) == 2
    assert qc.word_errors(ref, []) == 5


def test_single_misheard_word_in_short_sentence_passes():
    assert qc.Verdict(errors=1, words=5, heard="", max_wer=0.1).ok
    assert not qc.Verdict(errors=2, words=5, heard="", max_wer=0.1).ok
    assert qc.Verdict(errors=2, words=40, heard="", max_wer=0.1).ok


class _Backend:
    def __init__(self):
        self.seeds = []

    async def generate(self, text, voice_prompt, language, seed, instruct):
        self.seeds.append(seed)
        return np.full(SAMPLE_RATE, len(self.seeds) / 10, dtype=np.float32), SAMPLE_RATE


class _Check:
    """Pretends the n-th attempt has errors[n] word errors out of 20."""

    def __init__(self, errors, max_attempts=3, best_of=1):
        self.errors = list(errors)
        self.max_attempts = max_attempts
        self.best_of = best_of

    async def check(self, audio, sample_rate, text):
        return qc.Verdict(errors=self.errors.pop(0), words=20, heard="", max_wer=0.1)


@pytest.mark.asyncio
async def test_good_first_attempt_is_not_retried():
    backend = _Backend()
    await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=5, quality_check=_Check([0]))
    assert backend.seeds == [5]


@pytest.mark.asyncio
async def test_bad_attempt_is_retried_with_new_seed_and_best_is_kept():
    backend = _Backend()
    audio, _ = await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=5,
                                      quality_check=_Check([6, 3, 4]))
    assert backend.seeds == [5, 5 + QUALITY_RETRY_SEED_STEP, 5 + 2 * QUALITY_RETRY_SEED_STEP]
    assert audio[0] == pytest.approx(0.2)  # second attempt had the fewest errors


@pytest.mark.asyncio
async def test_retry_stops_once_an_attempt_passes():
    backend = _Backend()
    await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=None,
                           quality_check=_Check([6, 1, 0]))
    assert backend.seeds == [None, None]


class _Hears(_Check):
    """Every attempt fails; the n-th one is heard as heard[n]."""

    def __init__(self, heard, **kwargs):
        super().__init__([], **kwargs)
        self.heard = list(heard)

    async def check(self, audio, sample_rate, text):
        words = tuple(self.heard.pop(0).split())
        return qc.Verdict(errors=5, words=20, heard=" ".join(words), max_wer=0.1, heard_words=words)


@pytest.mark.parametrize("heard, attempts", [
    (["same words", "same words", "unused"], 2),
    (["one thing", "another thing", "a third"], 3),
    (["", "", ""], 3),  # silence is a dropout, so keep trying
])
@pytest.mark.asyncio
async def test_retry_stops_when_the_same_words_are_heard_again(heard, attempts):
    backend = _Backend()
    audio, _ = await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=5, quality_check=_Hears(heard))
    assert len(backend.seeds) == attempts
    assert audio[0] == pytest.approx(0.1)  # a tie keeps the first take


@pytest.mark.asyncio
async def test_failed_check_keeps_the_audio():
    class Broken(_Check):
        async def check(self, audio, sample_rate, text):
            return None

    backend = _Backend()
    await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=1, quality_check=Broken([]))
    assert backend.seeds == [1]


@pytest.mark.asyncio
async def test_best_of_two_generates_a_second_take_and_keeps_the_better():
    backend = _Backend()
    audio, _ = await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=5,
                                      quality_check=_Check([1, 0], best_of=2))
    assert backend.seeds == [5, 5 + QUALITY_RETRY_SEED_STEP]
    assert audio[0] == pytest.approx(0.2)


@pytest.mark.asyncio
async def test_best_of_two_keeps_the_first_take_on_a_tie():
    backend = _Backend()
    audio, _ = await generate_chunked(backend, "Kurzer Satz.", {}, language="de", seed=5,
                                      quality_check=_Check([0, 0], best_of=2))
    assert len(backend.seeds) == 2
    assert audio[0] == pytest.approx(0.1)


@pytest.mark.asyncio
async def test_pause_markers_insert_silence_between_segments():
    backend = _Backend()
    audio, sr = await generate_chunked(backend, "Erster Satz. [pause 1,5] Zweiter Satz.", {},
                                       language="de", seed=5, quality_check=_Check([0, 0]))
    assert backend.seeds == [5, 1005]
    assert len(audio) == 2 * SAMPLE_RATE + int(1.5 * SAMPLE_RATE)
    gap = audio[SAMPLE_RATE : SAMPLE_RATE + int(1.5 * SAMPLE_RATE)]
    assert np.all(gap == 0)


def test_disabled_setting_returns_no_check(monkeypatch):
    monkeypatch.setattr(qc, "load_settings", lambda: {"enabled": False, "max_wer": 0.1, "max_attempts": 3})
    assert qc.get_quality_check("de") is None
