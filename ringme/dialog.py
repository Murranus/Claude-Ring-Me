"""What is said on a call."""
import hmac, os
from pathlib import Path
from . import speech
from .phone import HungUp


class GaveUp(Exception):
    """You answered but nothing usable was heard. Nothing gets approved."""


class Conversation:
    def __init__(self, phone, cfg, log=lambda m: None):
        self.phone, self.cfg, self.log, self.n = phone, cfg, log, 0

    def say(self, text, interruptible=True):
        self.n += 1
        path = Path(self.phone.dir) / ("say%d.wav" % self.n)
        speech.speak_to_file(self.cfg, text, path)
        self.log("said: " + speech.redact(text))
        return self.phone.play(path, interruptible)

    def hear(self, wait=8.0):
        """('key', '1'), ('speech', 'words') or ('nothing', '')"""
        self.n += 1
        kind, value = self.phone.listen(Path(self.phone.dir) / ("heard%d.wav" % self.n), wait)
        if kind != "speech":
            return kind, value or ""
        try:
            text = speech.transcribe(self.cfg, value)
        except Exception as e:
            self.log("speech recognition failed: %r" % e)
            key = self.say("I'm having trouble understanding speech right now. Please use the keypad.")
            return ("key", key) if key else ("nothing", "")
        self.phone.check()
        self.log("heard: " + speech.redact(text))
        return ("speech", text) if text else ("nothing", "")

    def ask(self, text, wait=8.0):
        key = self.say(text)
        return ("key", key) if key else self.hear(wait)

    def bye(self, text):
        self.say(text + " Bye.", interruptible=False)

    # ---- building blocks ----
    def confirm(self, text):
        """Read an instruction back. True = send it, False = say it again, or replacement words."""
        prompt = "I heard: %s. Say yes please or press 1 to send it. Say no thanks or press 2 to say it again." % text.rstrip(".")
        for _ in range(3):
            kind, v = self.ask(prompt)
            if kind == "key" and v in "12" or kind == "speech" and speech.yes_or_no(v):
                return v == "1" or (kind == "speech" and speech.yes_or_no(v) == "yes")
            prompt = "Sorry. Press 1 to send it, or 2 to say it again."
        raise GaveUp()

    def instruction(self, first):
        text = first
        for _ in range(4):
            if text and self.confirm(text):
                return text
            kind, text = self.ask("Okay, go ahead.", 10)
            if kind != "speech":
                text = ""
        raise GaveUp()

    def pin(self, first=""):
        want = self.pin_code
        typed, tries, entered = first, 0, bool(first)
        while tries < 3:
            if not entered:
                k = self.say("Enter your PIN, then press pound." if tries == 0 else "That's not it. Try again, then press pound.")
                typed = k or ""
            while not typed.endswith(("#", "*")):
                kind, v = self.hear(12)
                if kind == "key":
                    typed += v
                elif kind == "speech" and speech.yes_or_no(v) == "no":
                    return False
                else:
                    break
            if typed.endswith("*"):
                return False
            if want and hmac.compare_digest(typed.rstrip("#").encode(), want.encode()):
                return True
            tries, entered = tries + 1, False
        raise GaveUp()

    # ---- the four kinds of call ----
    def permission(self, project, what, pin_reason):
        """('allow', '') | ('deny', message)"""
        intro = "Hi, it's Claude, working on %s. I'd like to %s. " % (project, what)
        if pin_reason:
            menu = ("This one needs your PIN, because %s. Enter your PIN, then pound, to approve. "
                    "Press star or say no thanks to refuse. Or tell me what to do instead." % pin_reason)
        else:
            menu = "Say yes please or press 1 to approve. Say no thanks or press 2 to refuse. Press 3 to hear it again. Or tell me what to do instead."
        prompt, misses = intro + menu, 0
        while misses < 3:
            kind, v = self.ask(prompt)
            if kind == "key":
                if pin_reason:
                    if v == "*":
                        return self._refused()
                    if self.pin(v):
                        return self._approved()
                    return self._refused()
                if v == "1":
                    return self._approved()
                if v == "2":
                    return self._refused()
                if v == "3":
                    prompt = intro + menu
                    continue
            elif kind == "speech":
                yn = speech.yes_or_no(v)
                if yn == "no":
                    return self._refused()
                if yn == "yes":
                    if not pin_reason or self.pin():
                        return self._approved()
                    return self._refused()
                # Short leftovers are usually a misheard yes or no, so ask again instead of treating them as an instruction.
                if len(v.split()) > 3:
                    text = self.instruction(v)
                    self.bye("Okay. I won't do that, and I'll follow your instruction instead.")
                    return "deny", "The user refused this by phone and said to do this instead: " + text
            misses += 1
            prompt = "Sorry, I didn't catch that. " + (
                "Enter your PIN and pound to approve, or press star to refuse." if pin_reason else "Press 1 to approve, or 2 to refuse.")
        raise GaveUp()

    def _approved(self):
        self.bye("Approved. I'll carry on.")
        return "allow", ""

    def _refused(self):
        self.bye("Okay, I won't do that.")
        return "deny", "The user refused this by phone. Don't try the same thing another way."

    def questions(self, project, questions):
        answers = {}
        lead = "Hi, it's Claude, working on %s. I have %s. " % (
            project, "a question" if len(questions) == 1 else "%d questions" % len(questions))
        for q in questions:
            opts = [o.get("label", "") for o in q.get("options", [])][:9]
            multi = bool(q.get("multiSelect"))
            listing = " ".join("%s %d for %s." % ("Press" if i == 0 else "", i + 1, speech.for_ears(o, 120)) for i, o in enumerate(opts))
            text = lead + speech.for_ears(q.get("question", ""), 500) + " " + listing + \
                (" You can pick several, then press pound. " if multi else "") + " Or say option and its number, or just tell me your answer."
            answers[q["question"]] = self._one_answer(text, opts, multi)
            lead = "Next question. "
        self.bye("Got it, thanks. I'll carry on.")
        return answers

    def _one_answer(self, text, opts, multi):
        prompt, misses = text, 0
        while misses < 3:
            kind, v = self.ask(prompt, 12)
            if kind == "key":
                picked = []
                while v:
                    if v.isdigit() and 1 <= int(v) <= len(opts) and opts[int(v) - 1] not in picked:
                        picked.append(opts[int(v) - 1])
                    if not multi or v in "#*":
                        break
                    kind, v = self.hear(6)
                    if kind != "key":
                        break
                if picked:
                    return ", ".join(picked)
            elif kind == "speech":
                pick, sure = speech.match_option(v, opts)
                if pick and (sure or self._is_it(pick)):
                    return pick
                if not pick:
                    return self.instruction(v)
            misses += 1
            prompt = "Sorry, I didn't catch that. Press the number of your choice, or say your answer."
        raise GaveUp()

    def _is_it(self, option):
        kind, v = self.ask("Did you mean %s? Say yes please or press 1. Otherwise say no thanks or press 2." % speech.for_ears(option, 120))
        return v == "1" if kind == "key" else kind == "speech" and speech.yes_or_no(v) == "yes"

    def finished(self, project, message):
        """An instruction to carry on with, or '' to stop here."""
        summary = speech.for_ears(message, 450)
        rest = speech.for_ears(message, 2500)
        tail = "" if not message.rstrip().endswith("?") else speech.for_ears(message.rstrip().split("\n")[-1], 400)
        if tail and tail not in summary:
            summary += " And my question is: " + tail
        prompt = ("Hi, it's Claude, working on %s. %s Tell me what to do next, say stop here or press 2 to finish, "
                  "or press 3 to hear %s." % (project, summary, "it again" if rest == summary else "more"))
        asked = message.rstrip().endswith("?")   # then "no" is an answer Claude needs, not "stop here"
        if asked:
            prompt = prompt.replace("say stop here or press 2 to finish", "or press 2 to finish").replace("Tell me what to do next", "Tell me your answer")
        misses = 0
        while misses < 3:
            kind, v = self.ask(prompt, 12)
            if kind == "key" and v == "2" or kind == "speech" and (
                    speech.yes_or_no(v) == "no" and not asked or v.lower().strip(" .!") in ("nothing", "that's all", "we're done", "nothing else", "goodbye", "stop here")):
                self.bye("Okay, I'll stop here.")
                return ""
            if kind == "key" and v == "3":
                prompt = rest + " What should I do next?"
                continue
            if kind == "speech":
                text = self.instruction(v)
                self.bye("On it.")
                return text
            misses += 1
            prompt = "Sorry, I didn't catch that. Tell me what to do next, or press 2 to finish."
        raise GaveUp()

    def notice(self, project, text):
        self.bye("Hi, it's Claude, working on %s. %s" % (project, text))
