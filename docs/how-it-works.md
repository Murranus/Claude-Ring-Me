# How it works

```mermaid
flowchart LR
  A[Claude Code needs you] -->|hook| B[ringme on your Mac]
  B -->|harmless or PIN?| C[baresip places the call]
  C <-->|Linphone's servers| D[Linphone on your iPhone]
  D -->|your voice or keys| E[whisper.cpp on your Mac]
  E --> B
  B -->|allow, refuse, answer or next task| A
```

1. **Claude Code reaches a point where it needs you.** Its [hooks](https://code.claude.com/docs/en/hooks) start ringme and wait for a reply. If you haven't run `ringme away`, ringme exits at once and nothing changes.
2. **ringme decides how careful to be.** `risk.py` checks the exact action. Known harmless actions accept a plain yes. Everything else needs the PIN.
3. **It calls you.** [baresip](https://github.com/baresip/baresip) signs in to Claude's Linphone account and rings yours. Linphone wakes your iPhone, even when the app is closed. The Mac's built-in voice does the talking.
4. **You answer.** Key presses are read directly. Speech is recorded until you pause, then transcribed on the Mac by [whisper.cpp](https://github.com/ggml-org/whisper.cpp).
5. **Claude Code gets your decision and carries on.** Free-form instructions are read back to you before they are sent.

There is no background service. Each call is started by a hook and cleans up after itself.

## When it rings

| Claude Code event | You hear |
|---|---|
| `PermissionRequest` | what it wants to do, and why it needs the PIN if it does |
| `PreToolUse` for `AskUserQuestion` | the question and its options |
| `Stop` | the result, if the turn took 3 minutes or more or ended with a question |
| `StopFailure` | that it had to stop, and why |

`UserPromptSubmit` is also used, only to note when a turn started.

## What needs the PIN

| A plain yes is enough | Needs the PIN |
|---|---|
| Editing files inside the project | Files outside the project; `.env`, keys, `.git`, `.github`, `.claude` and similar |
| Reading ordinary files, web searches, opening web pages | Reading files that may hold passwords |
| `git status`, `diff`, `log`, `show`, `add`, `commit` | `git push`, `reset`, `checkout` and other git commands |
| Common tests, linters and builds, such as `npm test`, `pytest`, `cargo build` | Deleting, installing, deploying, running scripts, `curl`, `sudo` |
| Simple read-only commands, such as `ls` or `grep` | Connected apps (MCP), and **anything unfamiliar** |

Commands with substitutions, redirects or background jobs need the PIN too, because they can hide something else. So a script that only prints "hello" also needs it. That is on purpose: a false alarm costs a few key presses.

Tests and builds run your project's own code. If your test command can do real damage, don't approve it with a plain yes.

## When something goes wrong

| What happens | Result |
|---|---|
| You miss the call, decline or hang up | Nothing approved. It tries again after 2 minutes, then 10, then 30 |
| It can't understand you | It asks again and offers the keypad. After three misses it hangs up. Nothing approved |
| Wrong PIN three times | It hangs up. Nothing approved |
| No internet, wrong password or a crash | Nothing approved |
| All tries are used up, or you run `ringme here` | Claude Code shows its normal prompt on the Mac |

## Privacy

- Speech is turned into text on your Mac. The recordings are deleted when the call ends.
- The call passes through Linphone's servers. Sign-in is encrypted. The sound is encrypted whenever the app accepts it, and you can [require that](settings.md).
- What you say reaches Claude as text, like anything you type into Claude Code.
- `~/.ringme/ringme.log` keeps what was said, with recognisable passwords and keys removed.
- Passwords and the PIN are kept in the macOS Keychain.

## What has been tested

Before release, complete calls were run from a real hook through a private phone server (TLS sign-in, encrypted audio) to a simulated phone that answered by voice and keypad. They covered approvals, refusals, PINs, questions, follow-up instructions, missed calls, retries, two sessions at once and broken speech recognition. In the last full run 27 of 28 checks passed. In the other, "yes please" was misheard and nothing was approved.

That simulator isn't in this repository yet. The tests that are here cover the safety rules, speech handling and settings, and run on macOS and Linux. **Not yet confirmed:** a real iPhone, Linphone's public servers, and the macOS voice and Keychain on a real call.
