# Compared with other tools

Other people have built good things for the same problem. This page says where Claude Ring Me does better, and where it doesn't. It is based on each project's public code and documentation, checked in December 2026. If something is wrong or out of date, please open an issue.

| | Claude Ring Me | [CallMeClaude](https://github.com/wutlu/callmeclaude) | [call-me](https://github.com/ZeframLou/call-me) | [Remote Control](https://code.claude.com/docs/en/remote-control) (built into Claude Code) |
|---|---|---|---|---|
| Reaches you by | app call | app call | normal phone call | push notification |
| Rings for permission prompts | yes | yes, by default only critical ones | no, calls when Claude decides to | notification |
| Paid account needed besides Claude | none | Apple Developer account for background ringing on iPhone | Telnyx or Twilio, and OpenAI | none |
| Voice API key | none | Gemini | OpenAI | not applicable |
| Speech recognition | on your Mac | Google Gemini | OpenAI | not applicable |
| Claude Code's permission mode | unchanged | bypass by default, can be kept | unchanged | unchanged |
| PIN for risky actions | yes | no | no | no |
| Phones | iPhone | iPhone, Android | any phone | iPhone, Android |
| Computer | Mac | Mac, Linux | wherever its Node/Bun server runs | wherever Claude Code runs |
| Natural back-and-forth conversation | no, short prompts | yes | yes | typed |
| Tested on real phones | **not yet** | see project | see project | yes |

## Where Claude Ring Me is stronger

- **Cost.** No phone number to rent, no per-minute fees and no $99-a-year Apple Developer membership.
- **Cautious by default.** Unknown actions need a PIN. CallMeClaude's defaults approve everything that isn't on its critical list. You can change that with its `approvals` and `sessionPermissions` settings.
- **Permission prompts.** call-me rings when Claude finishes or chooses to call. A permission prompt by itself doesn't make it ring.
- **Privacy.** Your voice isn't sent to an AI voice service.
- **Less to set up and audit.** No tunnel, no server left running, no app to build in Xcode, and no Python packages.

## Where others are stronger

- **Choose CallMeClaude** for a natural conversation, Android, Linux, calling Claude yourself, or having it operate the computer for you.
- **Choose call-me** if you want your real phone number to ring, on any phone, even without mobile data.
- **Choose Remote Control** if a notification is enough. It is official, needs no extra accounts, and lets you see and type in the session.

You can use Remote Control together with Claude Ring Me.
