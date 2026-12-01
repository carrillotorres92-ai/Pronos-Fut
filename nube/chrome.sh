#!/usr/bin/env bash
# Chromium del entorno de la nube para x_diario.py (como root necesita --no-sandbox).
exec "$(ls -d /opt/pw-browsers/chromium-*/chrome-linux64/chrome 2>/dev/null | head -1)" --no-sandbox "$@"
