# Claude Ring Me

Claude Code rings your iPhone when it needs you. You answer, it tells you what it wants, you talk or press keys, and it carries on. It costs nothing to run: no phone number, no paid API, no Apple Developer account. The command it installs is called `ringme`.

It rings for permission requests, for questions, when a long job is finished, when Claude ends by asking you something, and when Claude had to stop because of an error (such as a usage limit).

> **Status: early.** Complete encrypted calls have been tested against a simulated phone and a private phone server. It has not been confirmed on a real Mac and iPhone yet. Reports are welcome.

Needs a Mac with [Homebrew](https://brew.sh) and Python 3.9 or newer, [Claude Code](https://code.claude.com/docs), and an iPhone. This is an unofficial project, not affiliated with Anthropic or Linphone.

## Set it up (about 15 minutes)

**1. Make two free Linphone accounts** at https://subscribe.linphone.org (or in the app). One is for you, one is for Claude. They need different usernames, and possibly different email addresses. Use passwords you don't use anywhere else, without spaces or any of `" < > ; \`

**2. On your iPhone,** install the free app **Linphone** and sign in with *your* account. Allow notifications and the microphone.

**3. On your Mac,** open Terminal and run:

    git clone https://github.com/Murranus/Claude-Ring-Me.git
    cd Claude-Ring-Me
    ./install.sh

It installs two free programs with Homebrew (`baresip` places the call, `whisper.cpp` understands your speech), downloads the speech model (about 490 MB), and asks for the usernames, the password of Claude's account and a PIN of your choice.

**4. Open a new Terminal window and test it:**

    ringme call

Lock your iPhone first, so you know it rings when the app isn't open. If your Mac asks whether `baresip` may accept incoming connections, choose Allow.

**5. Restart any open Claude Code session.** Done.

## Every day

    ringme away       leaving: start ringing me (and keep the Mac awake)
    ringme here       I'm back: ask on screen as usual

Other commands: `ringme status`, `ringme doctor`, `ringme log`, `ringme setup`, `ringme uninstall`.

## On a call

| Claude wants | You can |
|---|---|
| something harmless | say "yes please" or press 1, say "no thanks" or press 2, press 3 to hear it again |
| something risky | enter your PIN then #, or press * to refuse |
| an answer | press the number, say "option two", or just say your answer |
| to know what's next | say what to do, or press 2 to finish |

You can also refuse and say what to do instead. It reads your words back before sending them. You can press a key while it is still talking. Two-word answers are understood much more reliably than a lone "yes" or "no".

## What needs the PIN

Everything, except a short list of harmless things: reading files, editing files inside the project, web searches, `git status/diff/log/add/commit`, and running tests or builds. So deleting, `git push`, installing, running scripts (including anything that could place a trade), connected apps, password files and anything unfamiliar all need the PIN. Yes, that means a script that merely prints "hello" does too.

Tests and builds run your project's own code, so if your test command can place real trades, don't approve it with a plain yes.

If you miss the call, hang up, or it can't understand you, **nothing is approved**. It rings again after 2, 10 and 30 minutes, then Claude Code shows its normal question on the Mac and waits.

ringme never changes Claude Code's permission mode. Anything you have already allowed there runs without a call. The PIN protects you from mishearing and from approving in a hurry. It is not a wall against a malicious program already running on your Mac as you.

## Good to know

- The Mac has to stay on, online, charging, with the lid open. This works with Claude Code running on your Mac, not with cloud sessions or chats on claude.ai.
- Your iPhone needs internet (Wi-Fi or mobile data). A call uses roughly 1 MB a minute.
- Speech is turned into text on your Mac, not in the cloud. The call itself goes through Linphone's servers. Sign-in is encrypted, and the sound is too when the app accepts it. To insist on it, set `"media_encryption": "srtp-mand"` in `~/.ringme/config.json`.
- Linphone's free service is for personal use and comes without guarantees.
- `~/.ringme/ringme.log` keeps what was said, with recognisable passwords and keys removed. Your PIN and passwords live in the macOS Keychain.

Settings you may like in `~/.ringme/config.json`: `"voice": "Daniel"` (British), `"finished_after_minutes": 10`, `"call_when_finished": false`, `"retry_minutes": [0, 5, 15]`, `"extra_safe_commands": ["make docs"]`.

## If it doesn't work

- **It doesn't ring:** `ringme doctor`, then `ringme call`. If it rings only while Linphone is open, turn on notifications for Linphone in iPhone Settings and sign out and in again in the app.
- **It rings but there is no sound:** in Linphone's settings, check that ICE is on for your account. Try mobile data instead of Wi-Fi to see which network is the problem.
- **"could not sign in":** the username or password of Claude's account is wrong. Run `ringme setup`.

## Remove it

`ringme uninstall` disconnects it from Claude Code and deletes the saved passwords. Then delete the `~/.ringme` folder and the `ringme` line in `~/.zshrc`.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Released under the [MIT license](LICENSE).

ringme relies on [baresip](https://github.com/baresip/baresip), [whisper.cpp](https://github.com/ggml-org/whisper.cpp) and [Linphone](https://www.linphone.org), which are installed separately and have their own licenses.
