#!/usr/bin/env bash
# Freigegebene PDFs prüfen und für https://www.ramge-pm.de/math/ bereitstellen.
#
#   scripts/publish.sh validate          nur die Freigabeliste prüfen (Pfade, Namen)
#   scripts/publish.sh check             validate, dazu jedes PDF auf Namen der
#                                             Schülerinnen und private Metadaten prüfen
#   scripts/publish.sh stage <ordner>    <ordner> leeren und mit PDFs und index.html füllen
#   scripts/publish.sh site <ordner>     wie stage, aber ohne Sperrliste: für GitHub Pages.
#                                        Die Prüfung auf Privates ist dann schon beim
#                                        Commit und Push gelaufen (scripts/check_private.py).
#
# Aufgerufen von make check-public / publish / publish-dry; die PDFs baut make vorher.
# Die Liste ist www/release.list, Aufbau dort. Was nicht darauf steht, geht nicht hinaus.
#
# Gesperrte Wörter: wie in scripts/check_private.py die Ordnernamen auf oberster Ebene des
# privaten Nachhilfe-Repos (außer common/, www/, build/) und jede Zeile seiner
# www/sperrwoerter.txt. Das Repo liegt unter $MATH_PRIVATE_REPO, Standard
# das private Nachbar-Repo. Ohne Sperrliste bricht das Skript ab.
set -euo pipefail

# poppler-utils und qpdf liegen auf diesem NixOS-Rechner nicht immer im Pfad.
if ! command -v pdftotext >/dev/null || ! command -v qpdf >/dev/null; then
  [[ -z ${WWW_IN_NIX_SHELL:-} ]] || { echo "pdftotext/qpdf fehlen auch in nix shell" >&2; exit 1; }
  export WWW_IN_NIX_SHELL=1
  exec nix shell nixpkgs#poppler-utils nixpkgs#qpdf -c "$0" "$@"
fi

wurzel=$(cd "$(dirname "$0")/.." && pwd)
cd "$wurzel"
liste=www/release.list
privat=${MATH_PRIVATE_REPO:-$wurzel/../../mathe-nachhilfe}  # check_private: allow
sperrdatei=$privat/www/sperrwoerter.txt

fehler() { echo "FEHLER: $*" >&2; fehlerzahl=$((fehlerzahl + 1)); }
fehlerzahl=0

# --- Liste einlesen und Pfade prüfen ------------------------------------------------
# Ergebnis: Felder je Eintrag in parallelen Arrays, Rubriken in Reihenfolge.
quellen=() ziele=() titel=() rubrik_je=()
rubriken=() beschreibungen=()

lies_liste() {
  [[ -f $liste ]] || { echo "FEHLER: $liste fehlt" >&2; exit 1; }
  local nr=0 zeile rubrik="" q z t rest
  declare -A gesehen=()
  while IFS= read -r zeile || [[ -n $zeile ]]; do
    nr=$((nr + 1))
    [[ -z ${zeile//[[:space:]]/} || $zeile == \#* ]] && continue
    if [[ $zeile =~ ^\[([^]]+)\][[:space:]]*(.*)$ ]]; then
      rubrik=${BASH_REMATCH[1]}
      rubriken+=("$rubrik")
      beschreibungen+=("${BASH_REMATCH[2]}")
      continue
    fi
    IFS=$'\t' read -r q z t rest <<<"$zeile"
    local wo="$liste:$nr"
    if [[ -z $q || -z $z || -z $t || -n ${rest:-} ]]; then
      fehler "$wo: erwartet Quelle<TAB>Zielname<TAB>Titel"; continue
    fi
    [[ -n $rubrik ]] || fehler "$wo: Eintrag vor der ersten [Rubrik]"
    if [[ $q == /* || $q =~ (^|/)\.\.?(/|$) || $q == *//* ]]; then
      fehler "$wo: $q ist kein sauberer relativer Pfad"; continue
    fi
    [[ $q == *.pdf ]] || { fehler "$wo: $q ist kein PDF"; continue; }
    [[ -f ${q%.pdf}.tex ]] || fehler "$wo: zu $q gibt es keine .tex — nur gebaute PDFs dürfen hinaus"
    [[ $z =~ ^[a-z0-9]+(-[a-z0-9]+)*\.pdf$ ]] \
      || fehler "$wo: Zielname '$z' — nur Kleinbuchstaben, Ziffern, Bindestriche, .pdf"
    [[ $z != index.pdf ]] || fehler "$wo: Zielname index.pdf ist reserviert"
    if [[ -n ${gesehen[$z]:-} ]]; then
      fehler "$wo: Zielname $z doppelt (auch Zeile ${gesehen[$z]})"
    fi
    gesehen[$z]=$nr
    quellen+=("$q") ziele+=("$z") titel+=("$t") rubrik_je+=("$rubrik")
  done <"$liste"
  [[ ${#quellen[@]} -gt 0 ]] || fehler "$liste nennt kein einziges PDF"
}

# --- gesperrte Wörter ---------------------------------------------------------------
sperrwoerter=()
lies_sperrwoerter() {
  local d w
  [[ -f $sperrdatei ]] || { echo "FEHLER: Sperrliste fehlt: $sperrdatei (MATH_PRIVATE_REPO setzen)" >&2; exit 1; }
  for d in "$privat"/*/; do
    d=${d%/}; d=${d##*/}
    case $d in common | www | build) continue ;; esac
    sperrwoerter+=("$d")
  done
  if [[ -f $sperrdatei ]]; then
    while IFS= read -r w || [[ -n $w ]]; do
      w=${w%%#*}; w=${w//[[:space:]]/}
      [[ -n $w ]] && sperrwoerter+=("$w")
    done <"$sperrdatei"
  fi
  [[ ${#sperrwoerter[@]} -gt 0 ]] || { echo "FEHLER: keine gesperrten Wörter gefunden" >&2; exit 1; }
}

muster() { local IFS='|'; echo "(${sperrwoerter[*]})"; }

# --- ein PDF prüfen -----------------------------------------------------------------
pruefe_pdf() {
  local q=$1 m treffer feld
  m=$(muster)
  [[ -f $q ]] || { fehler "$q fehlt — erst bauen"; return; }

  # Text, mit Seitenzahl je Fundstelle.
  local seiten s
  seiten=$(pdfinfo "$q" | awk '/^Pages:/{print $2}')
  for ((s = 1; s <= seiten; s++)); do
    treffer=$(pdftotext -f "$s" -l "$s" -layout "$q" - | grep -inwE "$m" || true)
    while IFS= read -r zeile; do
      [[ -n $zeile ]] && fehler "$q, Seite $s, Zeile ${zeile%%:*}: ${zeile#*:}"
    done <<<"$treffer"
  done

  # Metadaten aus dem Info-Wörterbuch.
  for feld in Title Author Subject Keywords Creator Producer; do
    treffer=$(pdfinfo "$q" | grep -E "^$feld:" | grep -iwE "$m" || true)
    [[ -z $treffer ]] || fehler "$q, Metadaten: $treffer"
  done

  # Das ganze PDF entpackt: XMP, Lesezeichen, eingebettete Bilder-Infos, lokale Pfade.
  local roh
  roh=$(qpdf --qdf --object-streams=disable "$q" - 2>/dev/null | LC_ALL=C tr -c '[:print:]\n' ' ')
  treffer=$(grep -oiwE "$m" <<<"$roh" | sort -u | tr '\n' ' ' || true)
  [[ -z $treffer ]] || fehler "$q, im PDF-Inneren (Metadaten, Lesezeichen o. ä.): $treffer"
  treffer=$(grep -oE "(/home/|/tmp/|/nix/store/|/run/user/|[A-Z]:\\\\Users|PTEX\.FileName|sync/gh)[^ )>]{0,60}" <<<"$roh" | sort -u | head -5 || true)  # check_private: allow
  [[ -z $treffer ]] || fehler "$q, lokaler Pfad im PDF: $(tr '\n' ' ' <<<"$treffer")"

  # Keine angehängten Dateien.
  local anhaenge
  anhaenge=$(pdfdetach -list "$q" | awk 'NR==1{print $1}')
  [[ ${anhaenge:-0} == 0 ]] || fehler "$q hat $anhaenge eingebettete Datei(en)"

  # Nur Hinweis: ungespeicherte Quelle heißt „Hash+“ in der Fußzeile.
  if [[ -n $(git status --porcelain -- "${q%.pdf}.tex" 2>/dev/null) ]]; then
    echo "Hinweis: ${q%.pdf}.tex ist nicht committet — die Fußzeile zeigt den Hash mit „+“." >&2
  fi
}

# --- index.html ---------------------------------------------------------------------
html() { local s=$1; s=${s//&/&amp;}; s=${s//</&lt;}; s=${s//>/&gt;}; s=${s//\"/&quot;}; printf '%s' "$s"; }

groesse() {
  local b=$1
  if ((b >= 1048576)); then
    printf '%s MB' "$(awk -v b="$b" 'BEGIN{printf "%.1f", b/1048576}' | tr . ,)"
  else
    printf '%s kB' "$(( (b + 1023) / 1024 ))"
  fi
}

schreibe_index() {
  local ziel=$1 i r k s b stand
  stand=$(date +%d.%m.%Y)
  {
    cat <<'KOPF'
<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mathematik – Grundlagen</title>
<meta name="description" content="Merkblätter, Übungsblätter und Lernkarten zur Grundlagenmathematik, als PDF für A4.">
<style>
  :root { --bg: #fdfcf9; --fg: #1d1d1b; --muted: #6b6a66; --link: #1f4e8c; --rule: #dcdad3; }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #18191b; --fg: #e8e6e1; --muted: #9c9a94; --link: #8fb4e8; --rule: #3a3b3e; }
  }
  html { background: var(--bg); color: var(--fg); }
  body { margin: 0; font-family: "Latin Modern Roman", "CMU Serif", serif; font-size: 1.125rem;
         line-height: 1.5; }
  main, footer { max-width: 44rem; margin: 0 auto; padding: 0 16px; }
  main { padding-top: 2rem; }
  h1 { font-size: 2rem; margin: 0 0 1rem; font-weight: normal; }
  h2 { font-size: 1.35rem; margin: 2rem 0 0.25rem; font-weight: normal;
       border-bottom: 1px solid var(--rule); padding-bottom: 0.2rem; }
  a { color: var(--link); }
  ul { padding-left: 1.2rem; }
  li { margin: 0.2rem 0; }
  .datei { color: var(--muted); font-size: 0.85rem; white-space: nowrap; }
  .rubrik { margin: 0 0 0.5rem; color: var(--muted); }
  .stand, footer { color: var(--muted); font-size: 0.9rem; }
  footer { padding-bottom: 2rem; border-top: 1px solid var(--rule); margin-top: 2rem; }
</style>
</head>
<body>
<main>
<h1>Mathematik – Grundlagen</h1>

<p>Merkblätter, Übungsblätter und Lernkarten zur Grundlagenmathematik – für Schüler, Eltern
und Lehrer. Alles als PDF für A4, zum Ausdrucken gedacht. Die Quellen liegen auf
<a href="https://github.com/NgarumaVTC/math">GitHub</a>.</p>
KOPF
    for ((r = 0; r < ${#rubriken[@]}; r++)); do
      printf '\n<h2>%s</h2>\n' "$(html "${rubriken[r]}")"
      [[ -z ${beschreibungen[r]} ]] || printf '<p class="rubrik">%s</p>\n' "$(html "${beschreibungen[r]}")"
      printf '<ul>\n'
      for ((i = 0; i < ${#quellen[@]}; i++)); do
        [[ ${rubrik_je[i]} == "${rubriken[r]}" ]] || continue
        s=$(pdfinfo "$ziel/${ziele[i]}" | awk '/^Pages:/{print $2}')
        b=$(stat -c %s "$ziel/${ziele[i]}")
        k="$s Seite"; ((s == 1)) || k="$s Seiten"
        printf '  <li><a href="%s">%s</a> <span class="datei">PDF, %s, %s</span></li>\n' \
          "${ziele[i]}" "$(html "${titel[i]}")" "$k" "$(groesse "$b")"
      done
      printf '</ul>\n'
    done
    cat <<FUSS

<p class="stand">© 2026 Axel Ramge. Alle Dateien stehen unter der Lizenz
<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.de">Creative Commons
Namensnennung – Weitergabe unter gleichen Bedingungen 4.0 (CC BY-SA 4.0)</a>: kopieren,
bearbeiten und übersetzen erlaubt, mit Namensnennung und unter derselben Lizenz.
Gesetzt in Latin Modern. Stand: $stand.</p>
</main>

<footer>
<p><a href="https://github.com/NgarumaVTC/math">Quellen</a> · <a href="https://www.ramge-pm.de/impressum.html">Impressum</a> · <a href="https://www.ramge-pm.de/datenschutz.html">Datenschutz</a></p>
</footer>
</body>
</html>
FUSS
  } >"$ziel/index.html"
}

# --- Ablauf -------------------------------------------------------------------------
befehl=${1:-}
case $befehl in
  validate | check | stage | site) ;;
  *) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac

lies_liste
[[ $befehl == site ]] || lies_sperrwoerter
if ((fehlerzahl > 0)); then
  echo "Abbruch: $fehlerzahl Fehler in $liste." >&2; exit 1
fi
if [[ $befehl == validate ]]; then
  echo "Freigabeliste in Ordnung: ${#quellen[@]} PDFs in ${#rubriken[@]} Rubriken."
  exit 0
fi

# check und stage prüfen beide jedes PDF — stage nie ohne Prüfung.
if [[ $befehl != site ]]; then
  for q in "${quellen[@]}"; do pruefe_pdf "$q"; done
  if ((fehlerzahl > 0)); then
    echo "Abbruch: $fehlerzahl Fund(e). Nichts veröffentlicht." >&2; exit 1
  fi
  echo "Geprüft: ${#quellen[@]} PDFs, keine gesperrten Wörter (${#sperrwoerter[@]}), keine privaten Metadaten."
  [[ $befehl == check ]] && exit 0
else
  for q in "${quellen[@]}"; do [[ -f $q ]] || fehler "$q fehlt — erst bauen und committen"; done
  ((fehlerzahl == 0)) || exit 1
fi

ziel=${2:-}
[[ $ziel == build/www ]] || { echo "FEHLER: stage schreibt nur nach build/www" >&2; exit 1; }
rm -rf -- "$ziel"
mkdir -p -- "$ziel"
for ((i = 0; i < ${#quellen[@]}; i++)); do
  cp -- "${quellen[i]}" "$ziel/${ziele[i]}"
done
schreibe_index "$ziel"
echo "Bereitgestellt in $ziel/: ${#quellen[@]} PDFs und index.html."
