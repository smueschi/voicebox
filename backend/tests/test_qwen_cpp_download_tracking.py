"""The GGUF repo holds several variants: only the chosen files decide."""

import asyncio
from pathlib import Path

import pytest

from backend import backends
from backend.backends import qwen_cpp_backend as qc
from backend.services.readiness import config_is_downloaded
from backend.utils import download_state


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_CACHE", str(tmp_path))
    monkeypatch.setattr(backends, "check_model_loaded", lambda _config: False)
    return next(c for c in backends._get_qwen_cpp_configs() if c.model_size == "0.6B")


def _add_files(cache: Path, names) -> None:
    repo = cache / ("models--" + qc.QWENTTS_HF_REPO.replace("/", "--"))
    snapshot = repo / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (repo / "refs").mkdir()
    (repo / "refs" / "main").write_text("abc")
    for name in names:
        (snapshot / name).write_bytes(b"x")


def _in_progress_while_loading(config) -> bool:
    seen = []

    async def load():
        seen.append(download_state.is_download_in_progress(config.hf_repo_id))

    asyncio.run(backends.track_model_download(config, load))
    return seen[0]


def test_cached_variant_loads_offline(config, tmp_path):
    _add_files(tmp_path, config.required_files)
    assert _in_progress_while_loading(config) is False


def test_other_variant_does_not_count(config, tmp_path):
    _add_files(tmp_path, ["qwen-talker-1.7b-base-Q8_0.gguf"])
    assert _in_progress_while_loading(config) is True


def test_readiness_finds_the_chosen_variant(config, tmp_path):
    assert config_is_downloaded(config) is False
    _add_files(tmp_path, config.required_files)
    assert config_is_downloaded(config) is True


def test_readiness_ignores_other_variants(config, tmp_path):
    _add_files(tmp_path, ["qwen-talker-1.7b-base-Q8_0.gguf"])
    assert config_is_downloaded(config) is False
