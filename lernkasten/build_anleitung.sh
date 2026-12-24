#!/bin/sh
# Builds the guides on learning with the box:
#   lernkasten_anleitung.org    -> build/lernkasten_anleitung.pdf     (English with Kiswahili)
#   lernkasten_anleitung.de.org -> build/lernkasten_anleitung.de.pdf  (German)
# Footer: source file | git hash of the source's last commit, date | page x/y.
# A "+" after the hash means the source has uncommitted changes.
set -e
cd "$(dirname "$0")"
for SRC in lernkasten_anleitung.org lernkasten_anleitung.de.org; do
TMP=build/tmp
rm -rf "$TMP"; mkdir -p "$TMP"
cp "$SRC" "$TMP/"

HASH=$(git log -1 --format=%h -- "$SRC")
DATE=$(git log -1 --format=%cd --date=format:%d.%m.%Y -- "$SRC")
[ -n "$HASH" ] || { HASH="new"; DATE=$(date +%d.%m.%Y); }
git diff --quiet HEAD -- "$SRC" 2>/dev/null || { HASH="$HASH+"; DATE=$(date +%d.%m.%Y); }
printf '\\newcommand\\githash{%s}\\newcommand\\gitdate{%s}\n' "$HASH" "$DATE" > "$TMP/gitinfo.tex"

(cd "$TMP" && emacs --batch "$SRC" -f org-latex-export-to-pdf >/dev/null 2>&1) \
  || { echo "export failed, see $TMP/*.log" >&2; exit 1; }
mv "$TMP/${SRC%.org}.pdf" build/
rm -rf "$TMP"
echo "build/${SRC%.org}.pdf ($HASH, $DATE)"
done
