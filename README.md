# Claude Ring Me

[![tests](https://github.com/Murranus/Claude-Ring-Me/actions/workflows/tests.yml/badge.svg)](https://github.com/Murranus/Claude-Ring-Me/actions/workflows/tests.yml) [![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Claude Code rings your iPhone when it needs you. You answer, talk or press a key, and it carries on.**

Free to run: no paid phone number, no voice API key, no Apple Developer account.

> **Status: early.** Complete encrypted calls work against a simulated phone on a private phone server. It has not been confirmed on a real Mac and iPhone yet, so expect rough edges and please [report what you find](https://github.com/Murranus/Claude-Ring-Me/issues).

[Install](#install) · [Use it](#use-it) · [How it works](docs/how-it-works.md) · [Compared with other tools](docs/comparison.md) · [Settings](docs/settings.md) · [Troubleshooting](docs/troubleshooting.md)

## Why

Claude Code can work alone for a long time, until it hits a permission prompt or a question. Then it waits, and if you walked away, it waits for hours. A notification is easy to miss. A ringing phone isn't.

> 📞 **Claude:** "Hi, it's Claude, working on weather-app. I'd like to run a command: npm test. Say yes please or press 1 to approve..."<br>
> 🧑 **You:** "Yes please."<br>
> 📞 **Claude:** "Approved. I'll carry on. Bye."

And when it matters more:

> 📞 **Claude:** "...I'd like to run a command: git push origin main. This one needs your PIN, because it pushes code to GitHub."<br>
> 🧑 **You:** *4 8 2 1 #*

## What it's for

| Situation | What happens |
|---|---|
| You leave a long refactor or build running and go out | It rings for each approval instead of sitting idle until you're back |
| Claude has to choose, such as Postgres or SQLite | It reads out the options. Press a number, say "option two", or answer in your own words |
| A long job is done | It tells you the result and asks what to do next. Say it, and the same session continues |
| Claude is about to do something you don't want | Refuse, and say what to do instead |
| Claude stops because of an error or usage limit | It rings to tell you, so you don't find out hours later |
| Several sessions run at once | They share one line and call one after the other |

It isn't the right tool if you need Android, Linux, cloud sessions or calls to a normal phone number. [The comparison](docs/comparison.md) lists alternatives.

## What makes it different

- **Cautious by default.** Anything not on a short list of harmless actions needs your PIN, so a misheard word can't approve it. Missing the call or hanging up never approves anything.
- **It leaves your permission settings alone.** It only answers the prompts Claude Code would have shown you anyway.
- **Your speech is transcribed on your Mac**, not by a cloud voice service.
- **No running costs.** Calls go app to app over the internet through free Linphone accounts.
- **Small enough to read.** About 1,300 lines of Python with no Python packages to install.

## Install

You need a Mac with [Homebrew](https://brew.sh) and Python 3.9 or newer, [Claude Code](https://code.claude.com/docs), and an iPhone. Allow about 15 minutes.

**1. Make two free Linphone accounts** at <https://subscribe.linphone.org>: one for you, one for Claude. Give each a strong password you don't use elsewhere, without spaces or any of `" < > ; \`

**2. On your iPhone**, install the free **Linphone** app and sign in with *your* account. Allow notifications and the microphone.

**3. On your Mac**, open Terminal and run:

```sh
git clone https://github.com/Murranus/Claude-Ring-Me.git
cd Claude-Ring-Me
./install.sh
```

This installs two free programs with Homebrew, downloads a speech model (about 490 MB), then asks for both usernames, the password of Claude's account, and a PIN you choose.

**4. Lock your iPhone, open a new Terminal window and place a test call:**

```sh
ringme call
```

If macOS asks whether `baresip` may accept incoming connections, choose **Allow**. If it doesn't ring, see [Troubleshooting](docs/troubleshooting.md).

**5. Restart any open Claude Code session.** That's it.

## Use it

| Command | What it does |
|---|---|
| `ringme away` | I'm leaving: ring me from now on, and keep the Mac awake |
| `ringme here` | I'm back: ask on screen as usual |
| `ringme status` | Is it on? |
| `ringme call` | Place a test call |
| `ringme doctor` | Check that everything is set up |
| `ringme log` | Show what happened recently |
| `ringme setup` | Change accounts or PIN |
| `ringme uninstall` | Disconnect from Claude Code and delete saved passwords |

On a call:

| Claude wants | You can |
|---|---|
| something harmless | say "yes please" or press **1**; say "no thanks" or press **2**; press **3** to hear it again |
| something risky | enter your **PIN**, then **#**; or press **\*** to refuse |
| an answer | press the number, say "option two", or say your answer |
| to know what's next | say what to do, or press **2** to finish |

You can press a key while it is still talking. Two-word answers are understood much better than a lone "yes" or "no".

**Keep in mind:** the Mac has to stay on, online and charging with the lid open, and your iPhone needs internet.

## What's in this repository

```
install.sh             copies ringme into ~/.ringme and starts setup
launcher.sh            becomes the "ringme" command
ringme/
  cli.py               the commands
  setup.py             setup, checks, connecting to Claude Code
  config.py            settings, Keychain, away mode
  hook.py              receives events from Claude Code, returns your answer
  risk.py              decides what needs the PIN
  phone.py             places the call, plays and records sound
  speech.py            text to speech, speech to text, short answers
  dialog.py            what is said on a call
tests/test_rules.py    tests for the safety rules, speech handling and settings
docs/                  how it works, comparison, settings, troubleshooting
```

## Contributing and license

Bug reports and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). For security problems, see [SECURITY.md](SECURITY.md). Released under the [MIT license](LICENSE).

Built on [baresip](https://github.com/baresip/baresip), [whisper.cpp](https://github.com/ggml-org/whisper.cpp) and [Linphone](https://www.linphone.org), which are installed separately and have their own licenses. This is an unofficial project, not affiliated with Anthropic or Linphone.
