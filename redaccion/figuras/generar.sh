#!/usr/bin/env bash
# Regenera SVG y PNG de las figuras: bash generar.sh   (necesita d2 y Google Chrome)
cd "$(dirname "$0")" || exit 1
CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
for f in *.d2; do
  n="${f%.d2}"
  d2 "$f" "$n.svg" || exit 1
  read -r w h < <(sed -n 's/.*viewBox="0 0 \([0-9]*\) \([0-9]*\)".*/\1 \2/p;' "$n.svg" | head -1)
  tmp="$(mktemp -d)"
  { printf '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}body>svg{display:block;width:%spx;height:%spx}</style>' "$w" "$h"; sed 's/<?xml[^>]*?>//' "$n.svg"; } > "$tmp/f.html"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=3 \
    --user-data-dir="$(cygpath -w "$tmp/perfil")" --window-size="$w,$h" \
    --screenshot="$(cygpath -w "$PWD/$n.png")" "file:///$(cygpath -m "$tmp/f.html")" 2>/dev/null
  echo "$n: ${w}x${h}"
done
