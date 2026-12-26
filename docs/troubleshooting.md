# Troubleshooting

Start with these two. They usually show what is wrong:

```sh
ringme doctor
ringme log
```

| Problem | Try this |
|---|---|
| `ringme: command not found` | Open a new Terminal window |
| `ringme call` says it could not sign in | The username or password of *Claude's* account is wrong. Run `ringme setup` |
| Nobody answered, and the phone never rang | Check that the iPhone is signed in to *your* account and is online |
| It rings only while Linphone is open | Allow notifications for Linphone in iPhone Settings, then sign out and in again in the app |
| It rings, but there is no sound | Check that ICE is on for your account in Linphone. Try mobile data instead of Wi-Fi to see which network is the cause |
| It can't hear you | Allow the microphone for Linphone in iPhone Settings |
| It keeps mishearing you | Use the keypad, or two-word answers such as "yes please" |
| The test call works, but Claude Code never rings | Run `ringme status` to check away mode is on, then restart the Claude Code session |
| It rings too often | Raise `finished_after_minutes`, or allow routine commands in Claude Code itself ([Settings](settings.md)) |
| It stopped ringing after a while | The Mac probably went to sleep. Keep the lid open and the charger in |

Still stuck? [Open an issue](https://github.com/Murranus/Claude-Ring-Me/issues) with the output of both commands. Read it first and remove anything private.

## Remove it

```sh
ringme uninstall
```

Then delete the `~/.ringme` folder and the `ringme` line in `~/.zshrc`. If you don't need them for anything else: `brew uninstall baresip whisper.cpp`.
