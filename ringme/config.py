"""Settings, secrets and small state files. Everything lives in ~/.ringme (only you can read it)."""
import json, os, subprocess, sys, time
from pathlib import Path

HOME = Path(os.environ.get("RINGME_HOME", str(Path.home() / ".ringme")))
CONFIG = HOME / "config.json"
AWAY = HOME / "away.json"
SESSIONS = HOME / "sessions"
LOG = HOME / "ringme.log"

DEFAULTS = {
    "claude_user": "",               # the free Linphone account Claude calls from
    "my_user": "",                   # the free Linphone account on your iPhone
    "domain": "sip.linphone.org",
    "server": "sip:sip.linphone.org;transport=tls",
    "stun_server": "stun:stun.linphone.org",
    "media_encryption": "srtp",      # srtp = encrypt when the phone supports it; srtp-mand = require; "" = off
    "ring_seconds": 45,
    "retry_minutes": [0, 2, 10, 30], # when to ring again if you miss it
    "finished_after_minutes": 3,     # ring for finished work only if the turn took at least this long
    "call_when_finished": True,
    "voice": "",                     # macOS voice name, e.g. "Daniel" for British; empty = system voice
    "speech_rate": 185,
    "model": str(HOME / "ggml-small.en.bin"),
    "whisper": "whisper-cli",
    "baresip": "baresip",
    "extra_safe_commands": [],       # e.g. ["make docs"]; approved by a plain yes instead of the PIN
}


def load():
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG.read_text()))
    except FileNotFoundError:
        pass
    return cfg


def write_private(path, text):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(str(tmp), str(path))


def save(cfg):
    keep = {k: v for k, v in cfg.items() if k in DEFAULTS and (v != DEFAULTS[k] or k.endswith("_user"))}
    write_private(CONFIG, json.dumps(keep, indent=2) + "\n")


def log(msg):
    try:
        HOME.mkdir(mode=0o700, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 2_000_000:
            os.replace(str(LOG), str(LOG) + ".1")
        fd = os.open(str(LOG), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write("%s [%d] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), os.getpid(), msg))
    except OSError:
        pass


# ---- secrets: macOS Keychain; a private file elsewhere (used by the tests) ----
def _secret_file(name):
    return HOME / ("secret-" + name)


def set_secret(name, value):
    if sys.platform == "darwin":
        # Sent over stdin as hex, so it never shows up in the process list.
        line = "add-generic-password -U -a ringme -s ringme-%s -X %s\n" % (name, value.encode().hex())
        r = subprocess.run(["security", "-i"], input=line, text=True, capture_output=True)
        if r.returncode or get_secret(name) != value:
            raise RuntimeError("could not save to the Keychain: " + r.stderr.strip())
    else:
        write_private(_secret_file(name), value)


def get_secret(name):
    if sys.platform == "darwin":
        r = subprocess.run(["security", "find-generic-password", "-a", "ringme", "-s", "ringme-" + name, "-w"],
                           text=True, capture_output=True)
        return r.stdout.rstrip("\n") if r.returncode == 0 else ""
    try:
        return _secret_file(name).read_text()
    except FileNotFoundError:
        return ""


def delete_secrets():
    for name in ("sip", "pin"):
        if sys.platform == "darwin":
            subprocess.run(["security", "delete-generic-password", "-a", "ringme", "-s", "ringme-" + name],
                           capture_output=True)
        elif _secret_file(name).exists():
            _secret_file(name).unlink()


# ---- away mode ----
def is_away():
    return AWAY.exists()


def turn_started(session):
    p = SESSIONS / _safe(session)
    write_private(p, str(time.time()))
    for old in SESSIONS.iterdir():
        if time.time() - old.stat().st_mtime > 7 * 86400:
            old.unlink()


def turn_minutes(session):
    try:
        return (time.time() - float((SESSIONS / _safe(session)).read_text())) / 60
    except (OSError, ValueError):
        return None


def _safe(s):
    return "".join(c for c in str(s) if c.isalnum() or c in "-_")[:80] or "none"
