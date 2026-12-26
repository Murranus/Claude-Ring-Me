"""Fast checks of the safety rules and speech handling. Run: python3 -m unittest discover -s tests"""
import json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["RINGME_HOME"] = tempfile.mkdtemp()
os.environ["CLAUDE_CONFIG_DIR"] = tempfile.mkdtemp()
from ringme import risk, setup, speech
from ringme.phone import Phone, CallError

CWD = os.path.realpath(tempfile.mkdtemp())


class Pin(unittest.TestCase):
    def bash(self, c):
        return risk.needs_pin("Bash", {"command": c}, CWD)

    def test_plain_yes_is_enough(self):
        for c in ["ls -la", "git status", "git diff HEAD~1 | head -50", "npm test", "npm run build && npm test", "pytest -q",
                  "cat src/app.py", "grep -rn foo src", "git add . && git commit -m 'fix login'", "npm test 2>&1 | tail -20",
                  "ls > /dev/null"]:
            self.assertIsNone(self.bash(c), c)

    def test_pin_needed(self):
        for c in ["rm -rf ~/Projects", "rm file", "git push", "git push origin main", "git -C /x push", "python trade.py", "python3 -c 'x'",
                  "node bot.js", "curl https://x.com", "ls; rm -rf .", "ls && git push", "ls & rm x", "echo $(rm x)", "echo `rm x`",
                  "echo hi > ~/.zshrc", "cat .env", "cat ~/.ssh/id_rsa", "sudo ls", "npm install left-pad", "pip install x",
                  "git reset --hard", "git checkout .", "git diff --output=/tmp/x", "ls\nrm x", "npm test --; kalshi buy", "find . -delete",
                  "FOO=1 rm x", "bash -c ls", "xargs rm", "tee x", "", "git commit --no-verify -m x", "cat 'a", "/bin/rm x", "\\rm x",
                  "echo hi >file", "git -c core.pager=x log", "cat <(rm x)", "echo ${X:=y}", "pytest || python bot.py",
                  "npm testx", "npm run deploy", "open -a Mail", "git log --ext-diff", "ringme here", "head secrets.json"]:
            self.assertIsNotNone(self.bash(c), c)

    def test_files(self):
        n = lambda t, p: risk.needs_pin(t, {"file_path": p}, CWD)
        self.assertIsNone(n("Write", CWD + "/src/a.py"))
        self.assertIsNone(n("Edit", "src/a.py"))
        os.symlink("/etc", CWD + "/link")
        for p in ["/etc/hosts", CWD + "/../x", CWD + "/.env", CWD + "/.git/hooks/pre-commit", CWD + "/link/hosts", "~/.zshrc", "",
                  CWD + "/.claude/settings.json", CWD + "/.github/workflows/x.yml", CWD + "/server.pem"]:
            self.assertIsNotNone(n("Edit", p), p)
        self.assertIsNotNone(risk.needs_pin("Write", {"file_path": "x.py"}, os.path.expanduser("~")))
        self.assertIsNotNone(n("Read", "~/.ssh/id_rsa"))
        self.assertIsNone(n("Read", "/tmp/notes.txt"))

    def test_other_tools(self):
        self.assertIsNotNone(risk.needs_pin("mcp__gmail__send", {}, CWD))
        self.assertIsNotNone(risk.needs_pin("BrandNewTool", {}, CWD))
        self.assertIsNone(risk.needs_pin("WebSearch", {"query": "x"}, CWD))
        self.assertIsNone(risk.needs_pin("Bash", {"command": "make docs"}, CWD, ["make docs"]))
        self.assertIsNotNone(risk.needs_pin("Bash", {"command": "make docs; rm x"}, CWD, ["make docs"]))


class YesNo(unittest.TestCase):
    def test_yes(self):
        for t in ["Yes.", "yeah", "Yep, go ahead.", "Yes please", "Sure, do it", "OK", "Approve it.", "Yes, yes.", "Go for it!"]:
            self.assertEqual(speech.yes_or_no(t), "yes", t)

    def test_no(self):
        for t in ["No.", "Nope", "No, don't do that.", "Don\u2019t.", "Please don't", "No thanks", "Do not approve it"]:
            self.assertEqual(speech.yes_or_no(t), "no", t)

    def test_neither(self):
        for t in ["", "Yes, but use staging", "yes no", "Is it safe?", "I'm not sure", "approve the other one", "please", "thank you",
                  "yesterday", "it's not okay", "know"]:
            self.assertIsNone(speech.yes_or_no(t), t)


class Ears(unittest.TestCase):
    def test_secrets_are_not_read_out(self):
        for t in ["export KEY=sk-ant-abc123def456", "password: hunter2", "ghp_abcdefghij12345", "token=abc"]:
            self.assertIn("hidden secret", speech.for_ears(t))
            self.assertNotIn("hunter2", speech.command_for_ears(t))

    def test_markdown(self):
        self.assertEqual(speech.for_ears("## Done\n\n- **Fixed** `a.py`\n- Tests pass"), "Done. Fixed a.py. Tests pass")

    def test_ghosts(self):
        for t in ["[BLANK_AUDIO]", " Thank you.", "(wind blowing)", "you"]:
            self.assertEqual(speech.clean_transcript(t), "")


class Options(unittest.TestCase):
    def test_match(self):
        o = ["Postgres", "SQLite", "Keep both"]
        for said, want in [("Option one.", ("Postgres", True)), ("two", ("SQLite", True)), ("The second one", ("SQLite", True)),
                           ("Use Postgres", ("Postgres", True)), ("posters", ("Postgres", False)), ("Keep both, please.", ("Keep both", True)),
                           ("option seven", (None, False)), ("Something else entirely", (None, False)), ("not Postgres, use Mongo", (None, False))]:
            self.assertEqual(speech.match_option(said, o), want, said)


class Settings(unittest.TestCase):
    def test_hooks_come_and_go_without_touching_yours(self):
        mine = {"permissions": {"defaultMode": "plan"}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say done"}]}]}}
        setup.SETTINGS.write_text(json.dumps(mine))
        setup.add_hooks("/x y/ringme")
        setup.add_hooks("/x y/ringme")
        s = json.loads(setup.SETTINGS.read_text())
        self.assertEqual(len(s["hooks"]["Stop"]), 2)
        self.assertEqual(s["permissions"], mine["permissions"])
        self.assertTrue(setup.hooks_present())
        setup.remove_hooks()
        self.assertEqual(json.loads(setup.SETTINGS.read_text()), mine)

    def test_username_cannot_inject_engine_settings(self):
        from ringme.phone import _quote_ok
        for bad in ['a>;x', 'a"b', "a b", "a\nb", ""]:
            self.assertRaises(CallError, _quote_ok, bad, "x")


if __name__ == "__main__":
    unittest.main()
