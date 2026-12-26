# Contributing

Bug reports and pull requests are welcome.

- ringme uses only Python's standard library (3.9 or newer), so there is nothing to install for development.
- Run the tests with `python3 -m unittest discover -s tests`.
- The rules for what needs the PIN are in `ringme/risk.py`. Anything not known to be harmless must need the PIN. Please add a test with any change there.
- If something goes wrong in a hook, it must end in "no decision", so Claude Code asks on screen. It must never end in an approval.

| File | What it does |
|---|---|
| `hook.py` | receives events from Claude Code and returns your answer |
| `phone.py` | places the call through baresip, plays and records sound |
| `speech.py` | text to speech, speech to text, understanding short answers |
| `dialog.py` | what is said on a call |
| `risk.py` | what needs the PIN |
| `setup.py`, `config.py`, `cli.py` | setup, settings, commands |

When you report a problem, include the output of `ringme doctor` and the relevant lines of `ringme log`. Read them first and remove anything private: the log contains what was said on your calls.
