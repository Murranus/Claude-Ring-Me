#!/bin/sh
# Starts ringme from its installed copy. Claude Code's hooks use this too.
export RINGME_LAUNCHER="$HOME/.ringme/bin/ringme"
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
export PATH
PYTHONPATH="$HOME/.ringme/app" exec python3 -s -m ringme.cli "$@"
