#!/usr/bin/env bash
# Starts the daily trainer and opens it in the Windows browser once it is ready.
# Used by the desktop shortcut; also works from a WSL terminal.
cd "$(dirname "$0")/.." || exit 1
USER_NAME="${1:-superkami32}"
opened=0
.venv/bin/python -u -m src.cli "$USER_NAME" --train 2>&1 | while IFS= read -r line; do
  printf '%s\n' "$line"
  if [ $opened -eq 0 ]; then
    url=$(printf '%s' "$line" | grep -o 'http://localhost:[0-9]*')
    if [ -n "$url" ]; then
      opened=1
      cmd.exe /c start "" "$url" >/dev/null 2>&1 || xdg-open "$url" >/dev/null 2>&1 || true
    fi
  fi
done
echo
read -rp "Trainer stopped. Press Enter to close this window."
