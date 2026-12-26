import json, os, shutil, signal, subprocess, sys, time
from . import config, hook, setup as setup_mod
from .dialog import Conversation, GaveUp
from .phone import CallError, HungUp, NoAnswer, answered_call

HELP = """ringme: Claude Code rings your iPhone when it needs you.

  ringme away       start ringing me (also keeps the Mac awake)
  ringme here       stop ringing me, I'm at the computer
  ringme status     is it on?
  ringme call       place a test call now
  ringme doctor     check that everything is set up
  ringme setup      set up, or change accounts and PIN
  ringme log        show what happened recently
  ringme uninstall  disconnect from Claude Code and delete saved passwords
"""


def _stop_caffeinate():
    try:
        pid = json.loads(config.AWAY.read_text()).get("pid")
        if pid and "caffeinate" in subprocess.run(["ps", "-p", str(pid), "-o", "comm="], text=True, capture_output=True).stdout:
            os.kill(pid, signal.SIGTERM)
    except (OSError, ValueError):
        pass


def away():
    if setup_mod.doctor():
        print("\nFix the lines above first.")
        return 1
    _stop_caffeinate()
    pid = None
    if shutil.which("caffeinate"):
        pid = subprocess.Popen(["caffeinate", "-is"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True).pid
    config.write_private(config.AWAY, json.dumps({"since": time.time(), "pid": pid}))
    print("\nAway mode is ON. Claude Code will ring your iPhone. Leave the lid open and the charger in.")
    return 0


def here():
    _stop_caffeinate()
    if config.AWAY.exists():
        config.AWAY.unlink()
    print("Away mode is OFF. Claude Code asks on screen as usual.")
    return 0


def test_call():
    cfg = config.load()
    print("Calling %s ..." % cfg["my_user"])
    try:
        with answered_call(cfg, config.get_secret("sip"), config.log) as p:
            print("Answered.")
            c = Conversation(p, cfg, config.log)
            for _ in range(3):
                kind, v = c.ask("Hi, it's Claude. This is a test call. Say a short sentence, or press any key.")
                if kind != "nothing":
                    break
            if kind == "nothing":
                c.bye("I couldn't hear you.")
                print("The call connected, but no sound came back from the phone.")
                return 1
            c.bye(("I heard: %s. It works." % v) if kind == "speech" else "You pressed %s. It works." % v)
            print("It works. Heard: %s" % v)
            return 0
    except NoAnswer as e:
        print("Nobody answered (%s)." % e)
    except HungUp:
        print("The call was hung up early.")
    except CallError as e:
        print("The call could not be placed: %s" % e)
    return 1


def main():
    a = sys.argv[1:]
    if a[:1] == [setup_mod.MARK] and len(a) == 2:
        return hook.main(a[1])
    cmd = a[0] if len(a) == 1 else ""
    if cmd == "setup":
        return setup_mod.setup(os.environ["RINGME_LAUNCHER"]) or 0
    if cmd == "status":
        print("Away mode is %s." % ("ON: Claude Code rings your iPhone" if config.is_away() else "OFF"))
        return 0
    if cmd == "log":
        print("\n".join(config.LOG.read_text().splitlines()[-40:]) if config.LOG.exists() else "Nothing yet.")
        return 0
    if cmd == "uninstall":
        here()
        setup_mod.remove_hooks()
        config.delete_secrets()
        print("Disconnected from Claude Code, and saved passwords deleted. You can now delete ~/.ringme")
        return 0
    f = {"away": away, "here": here, "call": test_call, "doctor": setup_mod.doctor}.get(cmd)
    if f:
        return f()
    print(HELP)
    return 0 if not a else 2


if __name__ == "__main__":
    sys.exit(main())
