#!/usr/bin/env bash
# Freigegebene PDFs und HTML-Seiten prüfen und für die Website bereitstellen.
#
#   scripts/publish.sh validate          nur die Freigabeliste prüfen (Pfade, Namen)
#   scripts/publish.sh check             validate, dazu jede Datei auf Namen der
#                                             Schülerinnen und private Metadaten prüfen,
#                                             HTML auch auf Anfragen an fremde Server
#   scripts/publish.sh stage <ordner>    <ordner> leeren und mit Dateien und index.html füllen
#   scripts/publish.sh site <ordner>     wie stage, aber ohne Sperrliste: für den Webserver
#                                        (www.ngarumavtc.org/math/, holt das Repo alle 15 min).
#                                        Die Prüfung auf Privates ist dann schon beim
#                                        Commit und Push gelaufen (scripts/check_private.py);
#                                        HTML wird auch hier auf fremde Anfragen geprüft.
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
quellen=() ziele=() titel=() titel_en=() ziele_en=() quellen_en=() rubrik_je=() arten=()
rubriken=() rubriken_en=() beschreibungen=() beschreibungen_en=()

# Datei für die englische Seite zu einer deutschen Quelle: die Fassung für Tanzania
# (….sw.*, Kiswahili mit englischen Fachwörtern), sonst die englische (….en.*).
fassung_en() {
  local q=$1 art=$2 b=${1%.de.$2}
  if [[ -f $b.sw.$art ]]; then printf '%s' "$b.sw.$art"; else printf '%s' "$b.en.$art"; fi
}

lies_liste() {
  [[ -f $liste ]] || { echo "FEHLER: $liste fehlt" >&2; exit 1; }
  local nr=0 zeile rubrik="" q z t te ze rest art qe
  declare -A gesehen=()
  while IFS= read -r zeile || [[ -n $zeile ]]; do
    nr=$((nr + 1))
    [[ -z ${zeile//[[:space:]]/} || $zeile == \#* ]] && continue
    if [[ $zeile =~ ^\[([^]|]+)\|([^]]+)\][[:space:]]*([^$'\t']*)$'\t'(.*)$ ]]; then
      rubrik=${BASH_REMATCH[1]}
      rubriken+=("$rubrik")
      rubriken_en+=("${BASH_REMATCH[2]}")
      beschreibungen+=("${BASH_REMATCH[3]}")
      beschreibungen_en+=("${BASH_REMATCH[4]}")
      continue
    elif [[ $zeile == \[* ]]; then
      fehler "$liste:$nr: erwartet [Rubrik|Rubric] Beschreibung<TAB>Description"; continue
    fi
    IFS=$'\t' read -r q z t te ze rest <<<"$zeile"
    local wo="$liste:$nr"
    if [[ -z $q || -z $z || -z $t || -z $te || -n ${rest:-} ]]; then
      fehler "$wo: erwartet Quelle<TAB>Zielname<TAB>Titel<TAB>English title[<TAB>English file]"; continue
    fi
    [[ -n $rubrik ]] || fehler "$wo: Eintrag vor der ersten [Rubrik]"
    if [[ $q == /* || $q =~ (^|/)\.\.?(/|$) || $q == *//* ]]; then
      fehler "$wo: $q ist kein sauberer relativer Pfad"; continue
    fi
    # PDF: gebaut, mit .tex daneben. HTML: eigenständige Seite, im Git committet.
    case $q in
      *.pdf)
        art=pdf
        [[ -f ${q%.pdf}.tex ]] || fehler "$wo: zu $q gibt es keine .tex — nur gebaute PDFs dürfen hinaus" ;;
      *.html)
        art=html
        git ls-files --error-unmatch -- "$q" >/dev/null 2>&1 \
          || fehler "$wo: $q ist nicht im Git — nur committete HTML-Seiten dürfen hinaus" ;;
      *) fehler "$wo: $q ist weder PDF noch HTML"; continue ;;
    esac
    qe=""
    if [[ -n ${ze:-} ]]; then
      [[ $ze =~ ^[a-z0-9]+(-[a-z0-9]+)*\.$art$ ]] \
        || fehler "$wo: English file '$ze' — nur Kleinbuchstaben, Ziffern, Bindestriche, .$art"
      qe=$(fassung_en "$q" "$art")
      [[ $q == *.de.$art && -f $qe ]] \
        || fehler "$wo: English file angegeben, aber weder ….sw.$art noch ….en.$art neben $q"
      [[ $art == pdf ]] || git ls-files --error-unmatch -- "$qe" >/dev/null 2>&1 \
        || fehler "$wo: $qe ist nicht im Git"
      [[ $ze != index.$art ]] || fehler "$wo: Zielname index.$art ist reserviert"
      if [[ -n ${gesehen[$ze]:-} ]]; then
        fehler "$wo: Zielname $ze doppelt (auch Zeile ${gesehen[$ze]})"
      fi
      gesehen[$ze]=$nr
    fi
    [[ $z =~ ^[a-z0-9]+(-[a-z0-9]+)*\.$art$ ]] \
      || fehler "$wo: Zielname '$z' — nur Kleinbuchstaben, Ziffern, Bindestriche, .$art"
    [[ $z != index.$art ]] || fehler "$wo: Zielname index.$art ist reserviert"
    if [[ -n ${gesehen[$z]:-} ]]; then
      fehler "$wo: Zielname $z doppelt (auch Zeile ${gesehen[$z]})"
    fi
    gesehen[$z]=$nr
    quellen+=("$q") ziele+=("$z") titel+=("$t") titel_en+=("$te") ziele_en+=("${ze:-}") quellen_en+=("$qe") rubrik_je+=("$rubrik") arten+=("$art")
  done <"$liste"
  [[ ${#quellen[@]} -gt 0 ]] || fehler "$liste nennt keine einzige Datei"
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

# --- eine HTML-Seite prüfen --------------------------------------------------------
# Die Seiten werden von Datenschutzerklärungen gedeckt, die keine Drittanbieter zulassen.
# Deshalb: keine Anfrage an einen fremden Server, und eine Content-Security-Policy, die
# der Browser selbst durchsetzt. Braucht keine Sperrliste, läuft also auch bei site.
pruefe_html_fremd() {
  local q=$1 flach treffer csp
  [[ -f $q ]] || { fehler "$q fehlt"; return; }
  # Zeilenumbrüche weg, damit auch über mehrere Zeilen verteilte Tags gefunden werden.
  flach=$(tr '\n\r\t' '   ' <"$q")
  local fremd='(https?:|//)'
  local m="\\b(src|srcset|poster|data|action|formaction|background|ping|manifest)\\s*=\\s*[\"']?\\s*$fremd"
  m+="|<link\\b[^>]*\\bhref\\s*=\\s*[\"']?\\s*$fremd|<base\\b"
  m+="|url\\(\\s*[\"']?\\s*$fremd|@import"
  m+="|\\.(src|href)\\s*=\\s*[\"'\\x60]$fremd|\\bfrom\\s*[\"']$fremd"
  m+="|\\b(fetch|sendBeacon|importScripts|import)\\s*\\(|\\bnew\\s+(XMLHttpRequest|WebSocket|EventSource|Worker|SharedWorker)\\b"
  treffer=$(grep -oiP "$m" <<<"$flach" | sort -u | head -5 || true)
  [[ -z $treffer ]] || fehler "$q, Anfrage an fremden Server möglich: $(tr '\n' ' ' <<<"$treffer")"
  csp=$(grep -oiP '<meta\b[^>]*http-equiv\s*=\s*["\x27]?Content-Security-Policy[^>]*>' <<<"$flach" || true)
  if [[ -z $csp ]]; then
    fehler "$q: <meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; …\"> fehlt"
  elif ! grep -qF "default-src 'none'" <<<"$csp" || grep -qiE "https?:|//|\*" <<<"$csp"; then
    fehler "$q: Content-Security-Policy muss default-src 'none' setzen und darf keinen Server erlauben: $csp"
  fi
}

pruefe_html() {
  local q=$1 m treffer
  m=$(muster)
  pruefe_html_fremd "$q"
  [[ -f $q ]] || return
  treffer=$(grep -inwE "$m" "$q" || true)
  while IFS= read -r zeile; do
    [[ -n $zeile ]] && fehler "$q, Zeile ${zeile%%:*}: ${zeile#*:}"
  done <<<"$treffer"
  treffer=$(grep -noE "(/home/|/tmp/|/nix/store/|/run/user/|[A-Z]:\\\\Users|file:|sync/gh)[^ \"'<>]{0,60}" "$q" | head -5 || true)  # check_private: allow
  [[ -z $treffer ]] || fehler "$q, lokaler Pfad: $(tr '\n' ' ' <<<"$treffer")"
  if [[ -n $(git status --porcelain -- "$q" 2>/dev/null) ]]; then
    echo "Hinweis: $q ist nicht committet — der Webserver veröffentlicht nur den gepushten Stand." >&2
  fi
}

pruefe() { if [[ $1 == *.html ]]; then pruefe_html "$1"; else pruefe_pdf "$1"; fi; }

# --- index.html ---------------------------------------------------------------------
# Am Ende der Startseiten: der Lernkasten aus dem Nachbar-Repo NgarumaVTC/lernkasten. Seine
# PDFs liegen dort im Git und werden direkt von GitHub verlinkt, nicht hierher kopiert.
lernkasten() {
  local gh=https://github.com/NgarumaVTC/lernkasten
  local raw=$gh/raw/main
  if [[ $1 == en ]]; then
    cat <<LK

<h2>Learning box</h2>
<p class="rubrik">A Leitner box for A7 flashcards, built from corrugated cardboard and glued with white glue. Cards you know move on and come back less often; cards you do not know go back to the first compartment.</p>
<ul>
  <li><a href="$raw/build/montage.pdf">Assembly instructions with cutting list</a> <span class="datei">PDF, English, Kiswahili and German</span></li>
  <li><a href="$raw/build/lernkasten_anleitung.sw.pdf" hreflang="sw">How to learn with the learning box</a> <span class="datei">PDF, Kiswahili and English</span></li>
  <li><a href="$raw/karten/build/leitner.sw.pdf" hreflang="sw">Flashcards for the learning box, to cut out</a> <span class="datei">PDF, Kiswahili and English</span></li>
  <li><a href="$raw/karten/build/blanko.pdf">Blank flashcards, to cut out</a> <span class="datei">PDF</span></li>
  <li><a href="$gh">Everything about the learning box</a> <span class="datei">GitHub: drawings, cutting jig, sources</span></li>
</ul>
LK
  else
    cat <<LK

<h2>Lernkasten</h2>
<p class="rubrik">Ein Leitner-Kasten für Karteikarten DIN A7, aus Wellpappe, mit Weißleim geklebt. Gewusste Karten wandern weiter und kommen seltener dran, nicht gewusste zurück ins erste Fach.</p>
<ul>
  <li><a href="$raw/build/montage.pdf">Montageanleitung mit Zuschnittliste</a> <span class="datei">PDF, englisch, Kiswahili und deutsch</span></li>
  <li><a href="$raw/build/lernkasten_anleitung.pdf">So lernst du mit dem Lernkasten</a> <span class="datei">PDF, deutsch</span></li>
  <li><a href="$raw/karten/build/leitner.pdf">Lernkarten zum Lernkasten, zum Ausschneiden</a> <span class="datei">PDF, deutsch</span></li>
  <li><a href="$raw/karten/build/blanko.pdf">Leere Karteikarten zum Ausschneiden</a> <span class="datei">PDF</span></li>
  <li><a href="$gh" hreflang="de">Alles zum Lernkasten</a> <span class="datei">GitHub: Zeichnungen, Schneidlade, Quellen</span></li>
</ul>
LK
  fi
}

html() { local s=$1; s=${s//&/&amp;}; s=${s//</&lt;}; s=${s//>/&gt;}; s=${s//\"/&quot;}; printf '%s' "$s"; }

groesse() {
  local b=$1
  if ((b >= 1048576)); then
    printf '%s MB' "$(awk -v b="$b" 'BEGIN{printf "%.1f", b/1048576}' | tr . ,)"
  else
    printf '%s kB' "$(( (b + 1023) / 1024 ))"
  fi
}

# Startseiten: englisch unter <ziel>/index.html, deutsch unter <ziel>/de/index.html.
# Die PDFs liegen einmal im Wurzelordner; die deutsche Seite verweist mit ../ darauf.
# Die englische Seite verlinkt die Fassung für Tanzania (Kiswahili mit englischen
# Fachwörtern), wo es eine gibt, sonst die englische, sonst die deutsche.
schreibe_index() {
  local ziel=$1 sprache=$2 datei vor i r k s b stand
  local t_titel t_lede t_sprache t_seite t_seiten t_webseite t_lizenz t_quellen t_impressum t_datenschutz umschalter
  stand=$(date +%Y-%m-%d)
  if [[ $sprache == en ]]; then
    datei=$ziel/index.html vor=""
    t_titel="Mathematics – Basics"
    t_lede='Fact sheets, worksheets and flashcards for basic mathematics (<span lang="sw">hisabati ya msingi</span>) – for learners, parents and guardians, teachers and trainers. Everything is a PDF for A4, meant to be printed.</p>
<p class="hinweis">The sheets for learners are in Kiswahili with the English terms beside them, because the exams are in English; the exercises lead step by step to exam English. The Kiswahili is not yet checked by a native speaker. The guide for parents and guardians is in English. The German originals are under DE.'
    t_sprache="German" t_seite="page" t_seiten="pages" t_webseite="web page"
    t_lizenz="© 2026 Axel Ramge. All files are licensed under <a href=\"https://creativecommons.org/licenses/by-sa/4.0/\">Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)</a>: copy, adapt and translate freely, with attribution and under the same licence. Set in Latin Modern. Updated $stand."
    t_quellen="Sources" t_impressum="Imprint (German)" t_datenschutz="Privacy (German)"
    umschalter='<span aria-current="page">EN</span> · <a href="de/" hreflang="de" lang="de">DE</a>'
  else
    mkdir -p -- "$ziel/de"
    datei=$ziel/de/index.html vor="../"
    t_titel="Mathematik – Grundlagen"
    t_lede="Merkblätter, Übungsblätter und Lernkarten zur Grundlagenmathematik – für Schüler, Eltern und Lehrer. Alles als PDF für A4, zum Ausdrucken gedacht."
    t_sprache="deutsch" t_seite="Seite" t_seiten="Seiten" t_webseite="Webseite"
    t_lizenz="© 2026 Axel Ramge. Alle Dateien stehen unter der Lizenz <a href=\"https://creativecommons.org/licenses/by-sa/4.0/deed.de\">Creative Commons Namensnennung – Weitergabe unter gleichen Bedingungen 4.0 (CC BY-SA 4.0)</a>: kopieren, bearbeiten und übersetzen erlaubt, mit Namensnennung und unter derselben Lizenz. Gesetzt in Latin Modern. Stand: $(date +%d.%m.%Y)."
    t_quellen="Quellen" t_impressum="Impressum" t_datenschutz="Datenschutz"
    umschalter='<a href="../" hreflang="en" lang="en">EN</a> · <span aria-current="page">DE</span>'
  fi
  {
    cat <<KOPF
<!doctype html>
<html lang="$sprache">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$t_titel</title>
<link rel="alternate" hreflang="en" href="https://www.ngarumavtc.org/math/">
<link rel="alternate" hreflang="de" href="https://www.ngarumavtc.org/math/de/">
<style>
  :root { --bg: #fdfcf9; --fg: #1d1d1b; --muted: #6b6a66; --link: #1f4e8c; --rule: #dcdad3; }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #18191b; --fg: #e8e6e1; --muted: #9c9a94; --link: #8fb4e8; --rule: #3a3b3e; }
  }
  html { background: var(--bg); color: var(--fg); }
  body { margin: 0; font-family: "Latin Modern Roman", "CMU Serif", serif; font-size: 1.125rem;
         line-height: 1.5; }
  header, main, footer { max-width: 44rem; margin: 0 auto; padding: 0 16px; }
  header { display: flex; justify-content: flex-end; padding-top: 0.75rem;
           font-size: 0.85rem; color: var(--muted); letter-spacing: 0.04em; }
  header a { color: var(--muted); text-decoration: none; }
  header a:hover { color: var(--link); text-decoration: underline; }
  header [aria-current] { color: var(--fg); }
  main { padding-top: 1rem; }
  h1 { font-size: 2rem; margin: 0 0 1rem; font-weight: normal; }
  h2 { font-size: 1.35rem; margin: 2rem 0 0.25rem; font-weight: normal;
       border-bottom: 1px solid var(--rule); padding-bottom: 0.2rem; }
  a { color: var(--link); }
  ul { padding-left: 1.2rem; }
  li { margin: 0.2rem 0; }
  .datei { color: var(--muted); font-size: 0.85rem; white-space: nowrap; }
  .rubrik, .hinweis { margin: 0 0 0.5rem; color: var(--muted); }
  .stand, footer { color: var(--muted); font-size: 0.9rem; }
  footer { padding-bottom: 2rem; border-top: 1px solid var(--rule); margin-top: 2rem; }
</style>
</head>
<body>
<header><nav aria-label="Language / Sprache">$umschalter</nav></header>
<main>
<h1>$t_titel</h1>

<p>$t_lede</p>
KOPF
    for ((r = 0; r < ${#rubriken[@]}; r++)); do
      local rn=${rubriken[r]} rb=${beschreibungen[r]}
      [[ $sprache == en ]] && { rn=${rubriken_en[r]}; rb=${beschreibungen_en[r]}; }
      printf '\n<h2>%s</h2>\n' "$(html "$rn")"
      [[ -z $rb ]] || printf '<p class="rubrik">%s</p>\n' "$(html "$rb")"
      printf '<ul>\n'
      for ((i = 0; i < ${#quellen[@]}; i++)); do
        [[ ${rubrik_je[i]} == "${rubriken[r]}" ]] || continue
        local tt=${titel[i]} lang_attr="" datei_i=${ziele[i]} sprache_i=$t_sprache art_i=${arten[i]}
        if [[ $sprache == en ]]; then
          tt=${titel_en[i]}
          if [[ -n ${ziele_en[i]} ]]; then
            datei_i=${ziele_en[i]} sprache_i="English"
            if [[ ${quellen_en[i]} == *.sw.* ]]; then
              sprache_i="Kiswahili and English" lang_attr=' hreflang="sw"'
            fi
          else
            lang_attr=' hreflang="de"'
          fi
        fi
        b=$(stat -c %s "$ziel/$datei_i")
        if [[ $art_i == html ]]; then
          printf '  <li><a href="%s%s"%s>%s</a> <span class="datei">%s, %s</span></li>\n' \
            "$vor" "$datei_i" "$lang_attr" "$(html "$tt")" "$t_webseite" "$sprache_i"
          continue
        fi
        s=$(pdfinfo "$ziel/$datei_i" | awk '/^Pages:/{print $2}')
        k="$s $t_seite"; ((s == 1)) || k="$s $t_seiten"
        printf '  <li><a href="%s%s"%s>%s</a> <span class="datei">PDF, %s, %s, %s</span></li>\n' \
          "$vor" "$datei_i" "$lang_attr" "$(html "$tt")" "$sprache_i" "$k" "$(groesse "$b")"
      done
      printf '</ul>\n'
    done
    lernkasten "$sprache"
    cat <<FUSS

<p class="stand">$t_lizenz</p>
</main>

<footer>
<p><a href="https://github.com/NgarumaVTC/math">$t_quellen</a> · <a href="/impressum.html">$t_impressum</a> · <a href="/datenschutz.html">$t_datenschutz</a></p>
</footer>
</body>
</html>
FUSS
  } >"$datei"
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
  echo "Freigabeliste in Ordnung: ${#quellen[@]} Dateien in ${#rubriken[@]} Rubriken."
  exit 0
fi

# check und stage prüfen beide jede Datei — stage nie ohne Prüfung.
if [[ $befehl != site ]]; then
  for ((i = 0; i < ${#quellen[@]}; i++)); do
    pruefe "${quellen[i]}"
    [[ -z ${ziele_en[i]} ]] || pruefe "${quellen_en[i]}"
  done
  if ((fehlerzahl > 0)); then
    echo "Abbruch: $fehlerzahl Fund(e). Nichts veröffentlicht." >&2; exit 1
  fi
  echo "Geprüft: ${#quellen[@]} Einträge (deutsch und für die englische Seite), keine gesperrten Wörter (${#sperrwoerter[@]}), keine privaten Metadaten."
  [[ $befehl == check ]] && exit 0
else
  for ((i = 0; i < ${#quellen[@]}; i++)); do
    [[ -f ${quellen[i]} ]] || fehler "${quellen[i]} fehlt — erst bauen und committen"
    if [[ ${arten[i]} == html ]]; then
      pruefe_html_fremd "${quellen[i]}"
      [[ -z ${ziele_en[i]} ]] || pruefe_html_fremd "${quellen_en[i]}"
    fi
  done
  ((fehlerzahl == 0)) || exit 1
fi

ziel=${2:-}
[[ $ziel == build/www ]] || { echo "FEHLER: stage schreibt nur nach build/www" >&2; exit 1; }
rm -rf -- "$ziel"
mkdir -p -- "$ziel"
for ((i = 0; i < ${#quellen[@]}; i++)); do
  cp -- "${quellen[i]}" "$ziel/${ziele[i]}"
  [[ -z ${ziele_en[i]} ]] || cp -- "${quellen_en[i]}" "$ziel/${ziele_en[i]}"
done
schreibe_index "$ziel" en
schreibe_index "$ziel" de
echo "Bereitgestellt in $ziel/: ${#quellen[@]} Einträge, index.html (en) und de/index.html."
