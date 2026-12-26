"""Text to speech (the Mac's own voice) and speech to text (Whisper, on your Mac). Nothing goes to the cloud."""
import array, difflib, re, subprocess, wave
from .phone import RATE, write_wav


def speak_to_file(cfg, text, path):
    cmd = ["say", "-o", str(path), "--file-format=WAVE", "--data-format=LEI16@%d" % RATE, "-r", str(cfg["speech_rate"])]
    if cfg["voice"]:
        cmd += ["-v", cfg["voice"]]
    # Text goes in on stdin, so words that start with "-" are never read as options.
    subprocess.run(cmd + ["-f", "-"], input=text, text=True, check=True, capture_output=True, timeout=60)


def transcribe(cfg, path):
    with wave.open(str(path)) as w:
        a = array.array("h", w.readframes(w.getnframes()))
    if not a:
        return ""
    peak = max(1, max(abs(x) for x in a))
    gain = min(8.0, 20000 / peak)
    up = array.array("h")            # Whisper wants 16 kHz
    for i, x in enumerate(a):
        y = a[i + 1] if i + 1 < len(a) else x
        up.append(int(x * gain))
        up.append(int((x + y) / 2 * gain))
    wav16 = str(path) + ".16k.wav"
    write_wav(wav16, bytes(4 * RATE // 2) + up.tobytes() + bytes(4 * RATE // 2), 2 * RATE)
    r = subprocess.run([cfg["whisper"], "-m", cfg["model"], "-f", wav16, "-l", "en", "-nt", "-np"],
                       text=True, capture_output=True, timeout=90)
    if r.returncode:
        raise RuntimeError("speech recognition failed: " + r.stderr.strip()[-300:])
    return clean_transcript(r.stdout)


# Things Whisper is known to "hear" in silence or noise.
_GHOSTS = {"you", "thank you", "thanks for watching", "thank you for watching", "bye", "so"}


def clean_transcript(text):
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|♪", " ", text)
    text = " ".join(text.split())
    return "" if re.sub(r"[^a-z ]", "", text.lower()).strip() in _GHOSTS else text


# ---- making written text listenable ----
_SECRETS = re.compile(
    r"(sk-[\w-]{8,}|gh[pousr]_\w{8,}|github_pat_\w+|xox[abpr]-[\w-]+|AKIA\w{12,}|eyJ[\w-]+\.[\w-]+\.[\w-]+"
    r"|(?i:(?:password|passwd|secret|token|api[_-]?key)\s*[=:]\s*)\S+|\b[0-9a-fA-F]{32,}\b)")


def redact(text):
    return _SECRETS.sub("a hidden secret", text)


def for_ears(text, limit=600):
    text = re.sub(r"```.*?(```|$)", " (some code) ", text, flags=re.S)
    text = redact(text)
    text = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://([^/\s]+)\S*", r"a link to \1", text)
    text = re.sub(r"^\s*\|.*\|\s*$", "", text, flags=re.M)
    text = re.sub(r"^\s*(#+|[-*•]|\d+\.)\s+", "", text, flags=re.M)
    text = re.sub(r"[`*_#>~]", "", text)
    text = re.sub(r"\s*\n+\s*", ". ", text.strip())
    text = re.sub(r"([.!?:;,])\s*\.(?=\s|$)", r"\1", text)
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    stop = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[:stop + 1] if stop > limit // 3 else cut.rsplit(" ", 1)[0] + "..."


def command_for_ears(cmd, limit=200):
    cmd = redact(" ".join(cmd.split()))
    long = len(cmd) > limit
    cmd = cmd[:limit]
    for a, b in ((" && ", ", then "), (" || ", ", or else "), (" | ", ", piped to "), (">>", " append to "), (">", " into ")):
        cmd = cmd.replace(a, b)
    cmd = re.sub(r"\s--?(?=\w)", " dash ", cmd)
    cmd = re.sub(r"[\"'`\\]", "", cmd)
    return cmd + (". That's only the start, the command is longer" if long else "")


# ---- understanding short answers ----
_YES = {"yes", "yeah", "yep", "yup", "yea", "sure", "ok", "okay", "approve", "approved", "allow", "correct", "right",
        "absolutely", "definitely", "affirmative", "go ahead", "do it", "go for it", "send it", "sounds good",
        "that's fine", "thats fine", "yes sir", "you can", "of course"}
_NO = {"no", "nope", "nah", "deny", "denied", "refuse", "reject", "cancel", "stop", "don't", "dont", "do not",
       "negative", "don't do it", "dont do it", "do not do it", "don't approve", "dont approve", "do not approve",
       "no way", "not now", "wrong", "don't do that", "dont do that", "do not do that", "don't allow it"}
_FILLER = {"please", "claude", "um", "uh", "hey", "thanks", "thank", "you", "it", "that", "well", "just", "one"}


def yes_or_no(text):
    """'yes', 'no', or None when it is anything else. 'Yes, but use staging' is None: it isn't a plain yes."""
    t = " ".join(re.sub(r"[^a-z' ]", " ", text.lower().replace("’", "'")).split())
    if not t:
        return None

    def covered(phrases, words):
        if not words:
            return True
        for n in range(min(4, len(words)), 0, -1):
            if " ".join(words[:n]) in phrases and covered(phrases, words[n:]):
                return True
        return words[0] in _FILLER and covered(phrases, words[1:])

    w = t.split()
    has = lambda phrases: any(" ".join(w[i:i + n]) in phrases for n in range(1, 5) for i in range(len(w) - n + 1))
    if has(_NO):
        return "no" if covered(_NO, w) else None
    return "yes" if has(_YES) and covered(_YES, w) else None


_NUMBERS = {"one": 1, "two": 2, "to": 2, "too": 2, "three": 3, "four": 4, "for": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
            "first": 1, "second": 2, "third": 3, "fourth": 4}


def match_option(text, options):
    """(option, certain). (None, False) means it is a free-form answer."""
    t = " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())
    m = re.fullmatch(r"(?:the )?(?:option |number |choice )?(\w+)(?: one| option)?(?: please)?", t)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NUMBERS.get(m.group(1), 0)
        if 1 <= n <= len(options):
            return options[n - 1], True
    plain = {o: " ".join(re.sub(r"[^a-z0-9 ]", " ", o.lower()).split()) for o in options}
    exact = [o for o, p in plain.items() if p and t == p]
    if len(exact) == 1:
        return exact[0], True
    said = re.sub(r"^(use|pick|choose|go with|let s use|let s go with|i want|i d like) | please$", "", t)
    close = sorted(((difflib.SequenceMatcher(None, said, p).ratio(), o) for o, p in plain.items()), reverse=True)
    if close and close[0][0] >= 0.6 and (len(close) == 1 or close[0][0] - close[1][0] > 0.1):
        return close[0][1], close[0][0] == 1.0
    return None, False
