"""What a plain "yes" may approve, and what needs your PIN.

The rule is: everything needs the PIN unless it is on the short list of things known to be harmless.
A missed case here costs you four key presses; the opposite mistake could cost files or money.
"""
import os, re, shlex

SENSITIVE = re.compile(
    r"(^|/)(\.env[\w.-]*|\.ssh|\.aws|\.gnupg|\.netrc|\.npmrc|\.pypirc|\.git|\.github|\.husky|\.claude|\.mcp\.json|\.ringme|"
    r"\.zshrc|\.zprofile|\.bashrc|\.bash_profile|\.profile|keychains|launchagents|id_(rsa|ed25519)[\w.]*)(/|$)"
    r"|credential|secret|private[_-]?key|\.(pem|p8|p12|key|keychain-db)$", re.I)

READ_ONLY = {"ls", "cat", "head", "tail", "wc", "grep", "egrep", "fgrep", "pwd", "echo", "which", "stat", "du", "df",
             "file", "cut", "basename", "dirname", "true", "uname", "whoami", "jq", "cd"}
GIT_SAFE = {"status", "diff", "log", "show", "add", "commit", "blame", "rev-parse", "ls-files"}
BUILD_OR_TEST = [("npm", "test"), ("npm", "run", "test"), ("npm", "run", "lint"), ("npm", "run", "build"),
                 ("npm", "run", "typecheck"), ("pnpm", "test"), ("pnpm", "lint"), ("pnpm", "build"), ("yarn", "test"),
                 ("yarn", "lint"), ("yarn", "build"), ("pytest",), ("python", "-m", "pytest"), ("python3", "-m", "pytest"),
                 ("cargo", "test"), ("cargo", "build"), ("cargo", "check"), ("go", "test"), ("go", "build"), ("go", "vet"),
                 ("tsc",), ("eslint",), ("ruff", "check"), ("mypy",)]
BAD_FLAGS = re.compile(r"^(-o.*|--output.*|--ext-diff|--textconv|--exec.*|--upload-pack.*|--no-verify|--amend|-c|--config.*)$")

# Only used to tell you *why* it wants the PIN; anything unlisted still needs it.
REASONS = [
    (r"\brm\b|\brmdir\b|\bunlink\b|-delete\b|\bshred\b|\btrash\b", "it deletes files"),
    (r"\bgit\s+(\S+\s+)*?push\b|\bgh\s+pr\b", "it pushes code to GitHub"),
    (r"\bgit\s+(reset|clean|checkout|restore|rebase|stash|branch\s+-D)\b", "it can throw away code changes"),
    (r"\b(kalshi|polymarket|trade|trading|order|buy|sell|bet)\w*", "it may place trades or orders"),
    (r"\bsudo\b", "it wants administrator rights"),
    (r"\b(deploy|publish|vercel|netlify|wrangler|kubectl|terraform|heroku|fly)\b", "it may publish or deploy something"),
    (r"\b(curl|wget|ssh|scp|rsync|nc)\b", "it talks to another computer"),
    (r"\b(install|brew|pip3?|npx|uvx)\b", "it installs or downloads software"),
    (r"\b(python3?|node|ruby|bash|sh|zsh|deno|bun|osascript)\b", "it runs a program"),
]


def _inside(path, cwd):
    if not path or not cwd:
        return False
    root = os.path.realpath(cwd)
    real = os.path.realpath(os.path.join(root, os.path.expanduser(path)))
    return real != root and os.path.commonpath([root, real]) == root and root not in ("/", os.path.realpath(os.path.expanduser("~")))


def _bash_is_harmless(cmd, extra):
    if any(" ".join(cmd.split()) == " ".join(e.split()) for e in extra):
        return True
    c = re.sub(r"\s(2>&1|[12]?>\s?/dev/null)(?=\s|$)", " ", cmd.strip())
    if not c or re.search(r"[`$<>\n\r(){}\\!]", c) or re.search(r"(?<!&)&(?!&)", c):
        return False
    for part in re.split(r"&&|\|\||[;|]", c):   # quotes are ignored on purpose: a split inside quotes only errs towards the PIN
        try:
            w = shlex.split(part)
        except ValueError:
            return False
        if not w:
            return False
        if any(BAD_FLAGS.match(x) for x in w[1:]) or any(SENSITIVE.search(x) for x in w):
            return False
        if w[0] in READ_ONLY:
            continue
        if w[0] == "git" and len(w) > 1 and w[1] in GIT_SAFE:
            continue
        if any(tuple(w[:len(b)]) == b for b in BUILD_OR_TEST):
            continue
        return False
    return True


def needs_pin(tool, inp, cwd, extra_safe=()):
    """The reason this needs the PIN, or None when a plain yes is enough."""
    inp = inp or {}
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        if SENSITIVE.search(path) or SENSITIVE.search(os.path.realpath(os.path.join(cwd or "/", os.path.expanduser(path)))):
            return "it changes a sensitive settings or password file"
        return None if _inside(path, cwd) else "it changes a file outside the project"
    if tool in ("Read", "Glob", "Grep", "LS", "NotebookRead"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "")
        full = os.path.realpath(os.path.join(cwd or "/", os.path.expanduser(path)))
        return "it reads a file that may hold passwords" if SENSITIVE.search(path) or SENSITIVE.search(full) else None
    if tool in ("WebSearch", "WebFetch", "ExitPlanMode", "TodoWrite", "Task", "Agent"):
        return None
    if tool == "Bash":
        cmd = str(inp.get("command", ""))
        if _bash_is_harmless(cmd, extra_safe):
            return None
        for pattern, why in REASONS:
            if re.search(pattern, cmd, re.I):
                return why
        return "it isn't on the list of harmless commands"
    if tool.startswith("mcp__"):
        return "it uses one of your connected apps"
    return "it isn't on the list of harmless actions"
