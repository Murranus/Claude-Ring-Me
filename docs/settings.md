# Settings

Settings live in `~/.ringme/config.json`. Change only what you need, and keep the lines that setup wrote. Changes apply from the next call.

```json
{
  "voice": "Daniel",
  "finished_after_minutes": 10,
  "extra_safe_commands": ["make docs"]
}
```

| Setting | Default | Meaning |
|---|---|---|
| `voice` | system voice | A macOS voice. `Daniel` is British. List them with `say -v '?'` |
| `speech_rate` | `185` | Words per minute |
| `call_when_finished` | `true` | Ring when a long job is done. It still rings if Claude ends with a question |
| `finished_after_minutes` | `3` | How long a turn must take before "finished" is worth a call |
| `ring_seconds` | `45` | How long to ring |
| `retry_minutes` | `[0, 2, 10, 30]` | Minutes to wait before each try. The first is the first call |
| `extra_safe_commands` | `[]` | Exact commands you may approve with a plain yes instead of the PIN |
| `media_encryption` | `"srtp"` | `"srtp"` encrypts the sound when the app accepts it, `"srtp-mand"` requires it, `""` turns it off |
| `domain`, `server`, `stun_server` | Linphone | For using your own SIP server |
| `model`, `whisper`, `baresip` | set by setup | Paths to the speech model and programs |

Accounts and the PIN are changed with `ringme setup`.
