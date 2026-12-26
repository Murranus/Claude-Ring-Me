#!/bin/sh
# Copies ringme into ~/.ringme and starts the setup questions.
set -e
here=$(cd "$(dirname "$0")" && pwd)
command -v python3 >/dev/null || { echo "Python 3 is missing. Run: xcode-select --install"; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "Python 3.9 or newer is needed."; exit 1; }
umask 077
mkdir -p "$HOME/.ringme/bin" "$HOME/.ringme/app"
rm -rf "$HOME/.ringme/app/ringme"
cp -R "$here/ringme" "$HOME/.ringme/app/ringme"
cp "$here/launcher.sh" "$HOME/.ringme/bin/ringme"
chmod 700 "$HOME/.ringme/bin/ringme"
line='export PATH="$HOME/.ringme/bin:$PATH"'
touch "$HOME/.zshrc"
grep -qF "$line" "$HOME/.zshrc" || printf '\n# ringme\n%s\n' "$line" >> "$HOME/.zshrc"
"$HOME/.ringme/bin/ringme" setup
echo "Open a new Terminal window so the ringme command is found."
