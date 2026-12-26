"""Install, check and remove."""
import getpass, hashlib, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
from . import config

SETTINGS = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude"))) / "settings.json"
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin"
MODEL_SHA1 = "db8a495a91d927739e50b3fc1cc4c6b8f6c2d022"   # from whisper.cpp's own model list
HOOKS = [("PermissionRequest", None, 4 * 3600), ("PreToolUse", "AskUserQuestion", 4 * 3600), ("Stop", None, 4 * 3600),
         ("StopFailure", None, 300), ("UserPromptSubmit", None, 5)]
MARK = "ringme-hook"


def _ours(h):
    return MARK in str(h.get("command", ""))


def _without_ours(settings):
    hooks = settings.get("hooks", {})
    for event in list(hooks):
        groups = []
        for g in hooks[event]:
            left = [h for h in g.get("hooks", []) if not _ours(h)]
            if left:
                groups.append(dict(g, hooks=left))
        if groups:
            hooks[event] = groups
        else:
            del hooks[event]
    if "hooks" in settings and not hooks:
        del settings["hooks"]
    return settings


def _read():
    return json.loads(SETTINGS.read_text() or "{}") if SETTINGS.exists() else {}


def _write(settings):
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    target = SETTINGS.resolve()
    mode = target.stat().st_mode & 0o777 if target.exists() else 0o600
    if target.exists():
        shutil.copy2(str(target), "%s.ringme-backup-%d" % (target, time.time()))
    tmp = target.with_name("settings.json.ringme-tmp")
    tmp.write_text(json.dumps(settings, indent=2) + "\n")
    tmp.chmod(mode)
    os.replace(str(tmp), str(target))


def add_hooks(launcher):
    s = _without_ours(_read())
    for event, matcher, timeout in HOOKS:
        g = {"hooks": [{"type": "command", "command": '"%s" %s %s' % (launcher, MARK, event), "timeout": timeout}]}
        if matcher:
            g["matcher"] = matcher
        s.setdefault("hooks", {}).setdefault(event, []).append(g)
    _write(s)


def remove_hooks():
    if SETTINGS.exists():
        _write(_without_ours(_read()))


def hooks_present():
    try:
        return sum(any(_ours(h) for g in gs for h in g.get("hooks", [])) for gs in _read().get("hooks", {}).values()) == len(HOOKS)
    except ValueError:
        return False


def sha1(path):
    h = hashlib.sha1()
    with open(str(path), "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def get_model(cfg):
    path = Path(cfg["model"])
    if path.exists():
        return
    print("Downloading the speech model (about 490 MB, one time)...")
    part = path.with_suffix(".part")
    with urllib.request.urlopen(MODEL_URL) as r, open(str(part), "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if sha1(part) != MODEL_SHA1:
        part.unlink()
        raise SystemExit("The speech model download was damaged. Run setup again.")
    os.replace(str(part), str(path))


def _ask(label, old=""):
    v = input("%s%s: " % (label, " [%s]" % old if old else "")).strip() or old
    v = v[4:] if v.startswith("sip:") else v
    return v.split("@")[0]


def setup(launcher):
    config.HOME.mkdir(mode=0o700, exist_ok=True)
    cfg = config.load()
    if sys.platform != "darwin":
        raise SystemExit("ringme setup is for macOS.")
    need = [f for b, f in (("baresip", "baresip"), ("whisper-cli", "whisper.cpp")) if not shutil.which(b)]
    if need:
        if not shutil.which("brew"):
            raise SystemExit("Homebrew is needed first: https://brew.sh")
        print("Installing %s with Homebrew..." % " and ".join(need))
        subprocess.run(["brew", "install"] + need, check=True)
    # Hooks may run without Homebrew on the PATH, so remember full paths.
    cfg["baresip"], cfg["whisper"] = shutil.which("baresip") or cfg["baresip"], shutil.which("whisper-cli") or cfg["whisper"]
    get_model(cfg)
    print("\nYou need two free Linphone accounts (README, step 1): one on your iPhone, one for Claude.\n")
    cfg["my_user"] = _ask("Username of the account on your iPhone", cfg["my_user"])
    cfg["claude_user"] = _ask("Username of Claude's account", cfg["claude_user"])
    if cfg["my_user"] == cfg["claude_user"] or not cfg["my_user"]:
        raise SystemExit("These must be two different accounts.")
    pw = getpass.getpass("Password of Claude's account (hidden%s): " % (", Enter keeps the saved one" if config.get_secret("sip") else ""))
    if pw:
        config.set_secret("sip", pw)
    while True:
        pin = getpass.getpass("Choose a PIN of 4 to 8 digits for risky approvals (hidden%s): " % (", Enter keeps the saved one" if config.get_secret("pin") else ""))
        if not pin and config.get_secret("pin"):
            break
        if pin.isdigit() and 4 <= len(pin) <= 8:
            config.set_secret("pin", pin)
            break
        print("Digits only, 4 to 8 of them.")
    config.save(cfg)
    add_hooks(launcher)
    print("\nDone. Your old Claude Code settings were backed up next to the originals.")
    print("Next: run  ringme call  and your iPhone should ring.")
    print("Restart any Claude Code session that is already open.")


def doctor():
    cfg, ok = config.load(), True
    for label, good, fix in [
        ("calling engine (baresip)", bool(shutil.which(cfg["baresip"])), "brew install baresip"),
        ("speech recognition (whisper)", bool(shutil.which(cfg["whisper"])), "brew install whisper.cpp"),
        ("speech model", os.path.exists(cfg["model"]), "run: ringme setup"),
        ("Mac voice (say)", bool(shutil.which("say")), "only on macOS"),
        ("both Linphone usernames", bool(cfg["claude_user"] and cfg["my_user"]), "run: ringme setup"),
        ("Linphone password saved", bool(config.get_secret("sip")), "run: ringme setup"),
        ("PIN saved", bool(config.get_secret("pin")), "run: ringme setup"),
        ("connected to Claude Code", hooks_present(), "run: ringme setup"),
    ]:
        print(("  ok   " if good else "  FIX  ") + label + ("" if good else "  ->  " + fix))
        ok = ok and good
    return 0 if ok else 1
