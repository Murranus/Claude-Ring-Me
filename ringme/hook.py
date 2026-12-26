"""Called by Claude Code. Any problem here means "no decision": Claude Code then asks on screen, as it always did."""
import fcntl, json, os, sys, time
from . import config, risk, speech
from .dialog import Conversation, GaveUp
from .phone import CallError, HungUp, NoAnswer, answered_call

DEADLINE = 4 * 3600 - 120       # just under the hook timeout set in setup.py


def place_call(cfg, talk, retries=None):
    """Ring, retrying on a schedule, until answered. Returns talk's result, or None (missed, or you came back)."""
    began = time.time()
    back = lambda: not config.is_away()
    for i, wait in enumerate(cfg["retry_minutes"] if retries is None else retries):
        until = time.time() + wait * 60
        while time.time() < until:
            if back():
                return None
            time.sleep(1)
        lock = _line(back, began)
        if lock is None:
            return None
        try:
            with answered_call(cfg, config.get_secret("sip"), config.log, back) as phone:
                config.log("answered")
                conv = Conversation(phone, cfg, config.log)
                conv.pin_code = config.get_secret("pin")
                return talk(conv)
        except (NoAnswer, HungUp, GaveUp) as e:
            config.log("no decision: %s %s" % (type(e).__name__, e))
        except CallError as e:
            config.log("call failed: %s" % e)
        finally:
            lock.close()
        if time.time() - began > DEADLINE:
            break
    return None


def _line(back, began):
    """Only one call at a time, even with several Claude Code sessions."""
    config.HOME.mkdir(mode=0o700, exist_ok=True)
    f = open(str(config.HOME / "line.lock"), "w")
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except OSError:
            if back() or time.time() - began > DEADLINE:
                f.close()
                return None
            time.sleep(0.5)


def describe(tool, inp):
    name = lambda k: speech.for_ears(os.path.basename(str(inp.get(k) or "a file")), 80)
    if tool == "Bash":
        said = speech.for_ears(str(inp.get("description") or ""), 150).rstrip(".")
        return "run a command: %s%s" % (speech.command_for_ears(str(inp.get("command", ""))), ". The purpose, in short: " + said if said else "")
    if tool in ("Edit", "MultiEdit", "Write"):
        return ("write the file " if tool == "Write" else "edit the file ") + name("file_path")
    if tool == "NotebookEdit":
        return "edit the notebook " + name("notebook_path")
    if tool == "Read":
        return "read the file " + name("file_path")
    if tool == "WebFetch":
        return "open " + speech.for_ears(str(inp.get("url", "a web page")), 120)
    if tool == "WebSearch":
        return "search the web for " + speech.for_ears(str(inp.get("query", "")), 120)
    if tool == "ExitPlanMode":
        return "start on this plan: " + speech.for_ears(str(inp.get("plan", "")), 700)
    if tool.startswith("mcp__"):
        parts = tool.split("__")
        return "use the %s app, action %s, with these details: %s" % (
            parts[1].replace("_", " "), parts[-1].replace("_", " "), speech.for_ears(json.dumps(inp), 250))
    return "use the tool " + tool


def handle(event, data, cfg):
    """The JSON to hand back to Claude Code, or None for no decision."""
    session = data.get("session_id", "")
    if event == "UserPromptSubmit":
        config.turn_started(session)
        return None
    if not config.is_away():
        return None
    project = speech.for_ears(os.path.basename((data.get("cwd") or "").rstrip("/")) or "your computer", 60)
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}

    if event == "PermissionRequest" and tool != "AskUserQuestion":
        why = risk.needs_pin(tool, inp, data.get("cwd"), cfg["extra_safe_commands"])
        config.log("permission wanted: %s (%s)" % (tool, why or "plain yes is enough"))
        got = place_call(cfg, lambda c: c.permission(project, describe(tool, inp), why))
        if not got:
            return None
        config.log("permission %s" % got[0])
        d = {"behavior": got[0]}
        if got[0] == "deny":
            d["message"] = got[1]
        return {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": d}}

    if event == "PreToolUse" and tool == "AskUserQuestion" and inp.get("questions"):
        got = place_call(cfg, lambda c: c.questions(project, inp["questions"]))
        if not got:
            return None
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                       "updatedInput": dict(inp, answers=got)}}

    if event == "Stop":
        msg = (data.get("last_assistant_message") or "").strip()
        if not msg or data.get("background_tasks"):
            return None
        minutes = config.turn_minutes(session)
        asking = msg.endswith("?") or "?" in msg.split("\n")[-1]
        long_enough = cfg["call_when_finished"] and minutes is not None and minutes >= cfg["finished_after_minutes"]
        if not (asking or long_enough):
            return None
        got = place_call(cfg, lambda c: (c.finished(project, msg),))
        if not got or not got[0]:
            return None
        config.turn_started(session)
        return {"decision": "block", "reason": "The user answered by phone (speech recognition, so small mishearings are possible): " + got[0]}

    if event == "StopFailure":
        kind = str(data.get("error") or "an error").replace("_", " ")
        place_call(cfg, lambda c: c.notice(project, "I had to stop because of a problem: %s. You'll need to restart me at the computer." % kind), [0])
    return None


def main(event):
    try:
        if os.environ.get("RINGME_OFF"):
            return 0
        data = json.load(sys.stdin)
        out = handle(event, data, config.load())
        if out:
            print(json.dumps(out))
    except Exception as e:                       # never break Claude Code
        config.log("hook error in %s: %r" % (event, e))
    return 0
