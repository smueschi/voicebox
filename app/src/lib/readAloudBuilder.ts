/**
 * Builds reference texts to read aloud for voice cloning. A good reference
 * runs 20–25 seconds, contains every important sound of the language, mixes
 * statements with a question and an exclamation (so the clone hears rising
 * and falling intonation), and is spoken in the tone the voice will be used
 * for. Each text is written by hand as one coherent passage, so it can be
 * read aloud without checking it first; no names, numbers or abbreviations,
 * since people read those differently and Whisper checks them poorly.
 */

export type ReadAloudStyle = 'explain' | 'sales' | 'conversation' | 'story';
export type BuilderLanguage = 'de' | 'en';

export const READ_ALOUD_STYLES: ReadAloudStyle[] = ['explain', 'sales', 'conversation', 'story'];
export const BUILDER_LANGUAGES: BuilderLanguage[] = ['de', 'en'];

export const TARGET_MIN_SECONDS = 20;
export const TARGET_MAX_SECONDS = 25;

/** Syllables per second at the pace each style is read. */
const SYLLABLE_RATE: Record<ReadAloudStyle, number> = {
  explain: 4.3,
  sales: 4.8,
  conversation: 4.6,
  story: 3.7,
};
/** Breath between sentences. */
const SENTENCE_PAUSE_SECONDS = 0.4;

/** Sounds the clone should hear at least once, matched on the lowercased sentence. */
const SOUNDS: Record<BuilderLanguage, Record<string, RegExp>> = {
  de: {
    ä: /ä/,
    ö: /ö/,
    ü: /ü/,
    'ich-Laut': /(?<!s)(?:[eiäöüy]|[lnr])ch/,
    'ach-Laut': /(?<!s)[aou]ch/,
    sch: /sch/,
    'st/sp': /\bs[tp]/,
    pf: /pf/,
    z: /z/,
    ng: /ng/,
    'ei/ai': /ei|ai/,
    'eu/äu': /eu|äu/,
    au: /(?<![äe])au/,
    'langer Vokal': /ie|ah|eh|oh|uh|ee|oo|aa/,
    'kurzer Vokal': /[aeiou](?:ss|ll|mm|nn|tt|ff|pp|ck)/,
    w: /w/,
    j: /\bj/,
    'h am Wortanfang': /\bh/,
  },
  en: {
    th: /th/,
    w: /\bw/,
    v: /v/,
    r: /r/,
    l: /l/,
    ng: /ng\b/,
    sh: /sh|tion/,
    ch: /ch/,
    j: /j|dge|\bge/,
    'long ee': /ee|ea/,
    oo: /oo/,
    'ou/ow': /ou|ow/,
    'ai/ay': /ai|ay/,
    'oi/oy': /oi|oy/,
    'h at start': /\bh/,
    'y at start': /\by/,
    'st/sp/sk': /\bs[tpkl]/,
    z: /z|\bis\b|\bas\b/,
  },
};

// Whole texts per language and style. "New text" steps through them in order.
const TEXTS: Record<BuilderLanguage, Record<ReadAloudStyle, string[]>> = {
  de: {
    explain: [
      'Heute schauen wir uns an, wie ein Haushaltsbudget eigentlich funktioniert. Zuerst schreibst du auf, was jeden Monat hereinkommt. Danach ziehst du die festen Kosten ab, also Miete, Versicherung und Strom. Und was bleibt übrig? Genau dieser Betrag zeigt dir, wie viel Spielraum du tatsächlich hast. Ich empfehle dir, es möglichst bald auszuprobieren!',
      'Heute erkläre ich dir, warum regelmässiges Sparen so viel bewirkt. Stell dir vor, du legst jeden Monat einen kleinen Betrag zur Seite. Am Anfang merkst du kaum etwas, und das ist völlig normal. Mit der Zeit wachsen aber auch die Zinsen auf deinen Zinsen. Es ist wie bei einer Pflanze: Sie wächst langsam, Schritt für Schritt. Und wann lohnt sich das? Früher, als du denkst!',
      'Heute geht es um sichere Passwörter, ein Thema, das viele unterschätzen. Ein gutes Passwort ist lang und für jedes Konto anders. Klingt nach Aufwand, oder? Genau dafür gibt es Passwortmanager, die merken sich alles für dich. Du musst dann nur ein starkes Passwort im Kopf behalten. Schütze vor allem dein Mailkonto, denn darüber lässt sich fast alles zurücksetzen!',
      'Heute zeige ich dir, wie du ein einfaches Brot selbst backst. Du brauchst dafür nur Mehl, Wasser, Salz und etwas Hefe. Zuerst knetest du den Teig, bis er schön glatt ist. Danach stellst du ihn zugedeckt beiseite und lässt ihn ruhen. Woran erkennst du, dass er bereit ist? Er hat sich ungefähr verdoppelt. Ein wenig Dampf im Ofen macht die Kruste jedes Mal herrlich knusprig!',
    ],
    sales: [
      'Kennst du das, wenn du ständig Termine hin und her schieben musst? Damit ist jetzt Schluss! Unsere App zeigt dir auf einen Blick, wann alle Zeit haben. Ein Klick genügt, und die Einladung ist verschickt. Keine langen Mailketten mehr und kein Kopfzerbrechen im Kalender. Probier es heute aus, die ersten Wochen sind völlig kostenlos.',
      'Stell dir vor, dein Morgen beginnt mit dem besten Kaffee deines Lebens. Unsere Bohnen werden täglich neu geröstet und schonend verpackt. Sobald er in deiner Tasse dampft, schmeckst du den Unterschied! Warum also noch länger gewöhnlichen Kaffee trinken? Bestell jetzt dein Probierpaket und lass dich überraschen. Wir liefern es direkt zu dir nach Hause.',
      'Hast du genug von vollen Fitnessstudios und langen Wartezeiten? Mit unserem Trainingsplan für zu Hause bist du völlig frei. Jede Übung wird dir Schritt für Schritt gezeigt, ganz ohne teure Geräte. Schon nach wenigen Wochen spürst du, wie viel kräftiger du dich fühlst, und du bekommst den Kopf frei! Melde dich jetzt an und starte noch heute.',
      'Endlich ein Velo, das in jede Wohnung passt! Unser Faltrad lässt sich in wenigen Sekunden zusammenklappen und unter dem Tisch verstauen. Es ist leicht, stabil und fährt sogar auf Kopfsteinpflaster ruhig. Wozu also noch mühsam einen Parkplatz suchen? Komm vorbei und mach eine Probefahrt, das ist völlig unverbindlich. Wir freuen uns auf dich!',
    ],
    conversation: [
      'Hey, schön, dass du anrufst! Ich wollte mich sowieso bei dir melden. Wie war eigentlich dein Wochenende? Bei uns war es ruhig, wir sind nur kurz am See spazieren gegangen, danach gab es Apfelkuchen. Das Wetter war erstaunlich warm für diese späte Jahreszeit. Sag mal, hast du am Freitag schon etwas vor? Ich würde mich freuen, wenn wir zusammen essen gehen.',
      'Du, ich brauche kurz deinen Rat. Mein Laptop ist heute Morgen einfach nicht mehr angegangen. Hast du so etwas schon einmal erlebt? Ich habe ihn ausgesteckt und wieder eingesteckt, aber nichts. Zum Glück habe ich gestern spät noch alles gesichert! Trotzdem bereitet mir das Kopfzerbrechen, denn ein neuer wäre ziemlich teuer. Kennst du jemanden, der so etwas lösen kann?',
      'Weisst du, was mir heute passiert ist? Ich stehe an der Kasse und merke plötzlich, dass mein Portemonnaie zu Hause liegt. Die Frau hinter mir hat einfach gelacht und meine Äpfel und das Brot bezahlt. Ja, wirklich! Morgen bringe ich ihr das Geld zurück, sie wohnt gleich um die Ecke. Solche Begegnungen machen den ganzen Tag schöner, findest du nicht?',
      'Sag mal, hast du Lust, am Sonntag wandern zu gehen? Ich habe eine schöne Route gefunden, nicht zu lang und mit toller Aussicht. Oben auf dem Gipfel gibt es sogar heisse Schokolade. Klingt doch verlockend, oder? Wir müssten früh los, sonst ist es zu spät für einen Parkplatz. Nimm eine warme Jacke mit, oben ist es kälter, und sag mir bis morgen Bescheid, ich freue mich!',
    ],
    story: [
      'Es war ein kalter Morgen im Herbst. Nebel lag über dem schlafenden Dorf, und die Strassen waren still. Plötzlich hörte ich ein leises Klopfen an der Tür. Wer konnte das so früh sein? Draussen stand ein kleiner Junge mit einem Korb voller Äpfel. Er lächelte und sagte nur: Die sind für euch!',
      'Als ich ein Kind war, verbrachte ich jeden Sommer bei meiner Grossmutter. Hinter ihrem Haus wuchsen Kirschen und Pflaumen, und die Äste hingen tief über den Zaun. Abends sassen wir auf der Bank und schauten in den Himmel. Weisst du noch, wie viele Sterne man dort sah? Ich vermisse diese Zeit heute noch. Es war einfach wunderschön!',
      'Der Zug stoppte mitten im Wald, und niemand wusste, warum. Draussen fielen schöne, dicke Flocken. Eine ältere Dame packte ihre Thermoskanne aus, und bald dampfte überall heisser Tee. Junge und alte Menschen lachten zusammen wie Freunde. Wer hätte das gedacht? Als wir weiterfuhren, waren wir richtig traurig!',
      'Hoch oben in den Bergen lebte ein alter Hirte mit seinem Hund. Jeden Abend zählte er seine Schafe. Eines Tages fehlte plötzlich ein junges Lamm. Wo konnte es nur sein? Der Hund lief hinaus und kam erst spät in der Nacht zurück. Neben ihm stapfte das kleine Lamm, müde, aber gesund. Was für eine Freude!',
    ],
  },
  en: {
    explain: [
      "Today we'll look at how a simple monthly budget really works. Start by writing down everything that comes in each month. Then subtract the fixed costs, such as rent, insurance and your phone. So what's left over? That amount shows you how much room you have to save and avoid surprises. Why not try it this evening? You'll see how easy it is!",
      "In this video, I'll explain why saving a little every month makes such a big difference. At first, it hardly shows. But over time, the interest starts to earn interest of its own. It is a bit like a young tree that grows slowly but steadily. So when does it really pay off? Sooner than most people think, and you'll enjoy watching it grow!",
      "Today I'll show you why strong passwords matter, though most of us just ignore them. A good password is long and different for every account. Sounds like a chore, doesn't it? That's why password managers exist. They remember everything and help you avoid the hassle. Then you only need one strong phrase. Protect your email first, because it can reset everything else!",
      "In this video, I'll show you how to bake a simple loaf of bread at home. You only need flour, water, salt and a little yeast. Start by kneading the dough until it feels smooth. Then cover it and let it rest. Stay patient for a while. How do you know when it's ready? Check whether it has roughly doubled in size. The smell from the oven is pure joy!",
    ],
    sales: [
      "Tired of chasing everyone just to find a time to meet? Those days are over! Our scheduling app shows you at a glance when your whole team is free. Book it with one click, and the invitation is on its way. Your inbox stays clear, and everyone knows the plan. Join today and start your free trial. You'll wonder how you ever worked without it.",
      "Imagine starting every morning with the best coffee of your life. Our beans are roasted by hand in small batches and shipped the same week. You'll taste the difference from the very first sip! Why settle for ordinary coffee any longer? Order your tasting box today and enjoy a real treat. Delivery is free, and it arrives right at your door.",
      "Sick of crowded gyms and long waiting lines? With our home training plan, you choose the pace. Every exercise is shown step by step, no expensive equipment needed. Within a few weeks, you'll feel stronger, sleep better and have more energy! Join today and start this week. Your body will thank you, and before long, so will your back and shoulders.",
      "Finally, a bike that fits in any apartment! Our folding bike packs down in seconds and slides right under your desk. It is light, tough and rides smoothly, even on rough cobblestones. Why keep searching for a parking spot every evening? Avoid the daily hunt. Just stop by our shop for a free test ride, no strings attached. We'd love to see you there!",
    ],
    conversation: [
      "Hey, it's so good to hear from you! I was just about to call. How was your weekend? Ours was pretty quiet, we only went for a short walk by the lake and stopped for a coffee. The weather was surprisingly warm for this time of year. Did you enjoy the concert? Say, is Friday evening free for you? We could grab dinner and catch up, my treat.",
      "Hey, can I ask your advice on something? My laptop just wouldn't turn on this morning. Has that ever happened to you? I unplugged it and plugged it back in, but nothing happened, not even a flash. Luckily, I saved all my files yesterday! It is still annoying, though, because a new one would really cost too much. Do you know anyone who could check it?",
      "You won't believe what happened today. I was at the checkout when I realized my wallet was still at home. The woman behind me just laughed and paid for my food, saying it was nothing. She had the kindest voice. I was so surprised! Tomorrow I'll drop the money off, she lives right around the corner. Moments like that make the whole day better, don't you think?",
      "Do you feel like going on a hike this Sunday? I found a lovely trail, not too long and with an amazing view. At the top, there's even a little hut that serves hot chocolate. Sounds tempting, doesn't it? We should just leave early to find a parking spot. Anyone else is welcome to join. Let me know by tomorrow, I'm really looking forward to it!",
    ],
    story: [
      'It was a chilly autumn morning. Fog hung over the village, and the streets were silent. Suddenly, I heard a shy knock at the door. Who could it be this early? Outside stood a small boy with a basket full of juicy apples. He smiled and said: This is for you!',
      "When I was a child, I spent every summer at my grandmother's house. Cherry trees grew behind the barn, and the air smelled as sweet as fresh hay. In the evening we sat on the porch, looking up at the sky. Do you remember how many stars you could see out there? I still miss those days. It was pure joy!",
      'The train stopped in the middle of the forest, and nobody knew why. Outside, snow fell as softly as feathers. An old lady opened her thermos and shared hot chocolate with everyone. Soon, young and old were laughing like friends. Who would have thought a delay could bring such joy? When we finally moved on, we were almost sad!',
      "High in the mountains lived an old shepherd with his loyal dog. Every evening he counted his sheep, each one by name. One day, a lamb was missing. Where is the little one? The dog stormed into the woods and didn't come back until late at night. Beside him walked the young lamb, tired but safe. What a joyful reunion!",
    ],
  },
};

export interface BuiltText {
  text: string;
  language: BuilderLanguage;
  /** Share of the language's sound list the text contains, 0..1. */
  coverage: number;
  /** Sounds from the list the text does not contain. */
  missing: string[];
  estSeconds: number;
}

/** Number of texts for `language` and `style`. */
export function countReadAloudTexts(language: BuilderLanguage, style: ReadAloudStyle): number {
  return TEXTS[language][style].length;
}

/** A text of about 20–25 seconds for `language` and `style`; `seed` picks which one. */
export function buildReadAloudText(
  language: BuilderLanguage,
  style: ReadAloudStyle,
  seed: number,
): BuiltText {
  const texts = TEXTS[language][style];
  const text = texts[((seed % texts.length) + texts.length) % texts.length];
  const lower = text.toLowerCase();
  const all = Object.keys(SOUNDS[language]);
  const missing = all.filter((sound) => !SOUNDS[language][sound].test(lower));
  const sentences = text.split(/(?<=[.!?])\s+/).filter(Boolean).length;
  const seconds =
    countSyllables(lower, language) / SYLLABLE_RATE[style] + sentences * SENTENCE_PAUSE_SECONDS;
  return {
    text,
    language,
    coverage: (all.length - missing.length) / all.length,
    missing,
    estSeconds: Math.round(seconds),
  };
}

function countSyllables(text: string, language: BuilderLanguage): number {
  const words = text.match(/[\p{L}']+/gu) ?? [];
  let count = 0;
  for (const word of words) {
    let syllables = (word.match(/[aeiouyäöü]+/g) ?? []).length;
    // English silent final e (make, time), but not -le (little).
    if (language === 'en' && /[^aeiouyl]e$/.test(word) && syllables > 1) syllables--;
    count += Math.max(1, syllables);
  }
  return count;
}
