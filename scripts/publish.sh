#!/usr/bin/env bash
# Freigegebene PDFs und HTML-Seiten prüfen und für die Website bereitstellen.
# Eine Sprache je Repo; Texte der Startseite aus www/site.conf des aufrufenden Repos.
#
#   publish.sh validate          nur die Freigabeliste prüfen (Pfade, Namen)
#   publish.sh check             validate, dazu jede Datei auf gesperrte Wörter und
#                                     private Metadaten prüfen, HTML auch auf Anfragen an
#                                     fremde Server
#   publish.sh stage <ordner>    <ordner> leeren und mit Dateien und index.html füllen
#   publish.sh site <ordner>     wie stage, aber ohne Sperrliste: für einen Webserver, der
#                                das Repo selbst holt. Die Prüfung auf Privates ist dann
#                                schon beim Commit und Push gelaufen (check_private.py);
#                                HTML wird auch hier auf fremde Anfragen geprüft.
#
# Liste: www/release.list im aufrufenden Repo. Was nicht darauf steht, geht nicht hinaus.
#   [Rubrik] Beschreibung                       beginnt eine Rubrik der Startseite
#   Quelle<TAB>Zielname<TAB>Titel[<TAB>Sprache]  ein Eintrag; Sprache ersetzt site_sprache
#   Quelle mit tools: davor liegt in learning-tools (z. B. tools:dice-deck/dice-deck.en.html).
#
# www/site.conf (Shell-Variablen, wird eingelesen): site_lang, site_titel, site_url,
# site_lede (HTML), site_lizenz (HTML, {stand} wird ersetzt), site_fuss (HTML),
# site_sprache, site_seite, site_seiten, site_webseite, site_datum (date-Format).
# Optional www/extra.html: wird nach den Rubriken eingefügt (geprüft wie eine HTML-Seite).
#
# Gesperrte Wörter: dieselben wie in check_private.py, also aus der Datei .check-private
# des aufrufenden Repos. Ohne Sperrliste bricht das Skript ab.
set -euo pipefail

# poppler-utils und qpdf liegen auf diesem NixOS-Rechner nicht immer im Pfad.
if ! command -v pdftotext >/dev/null || ! command -v qpdf >/dev/null; then
  [[ -z ${WWW_IN_NIX_SHELL:-} ]] || { echo "pdftotext/qpdf fehlen auch in nix shell" >&2; exit 1; }
  export WWW_IN_NIX_SHELL=1
  exec nix shell nixpkgs#poppler-utils nixpkgs#qpdf -c "$0" "$@"
fi

# Das Skript liegt in learning-tools; gearbeitet wird im Repo, aus dem es aufgerufen wird.
werkzeuge=$(cd "$(dirname "$0")/.." && pwd)
wurzel=$(git rev-parse --show-toplevel)
cd "$wurzel"
liste=www/release.list

fehler() { echo "FEHLER: $*" >&2; fehlerzahl=$((fehlerzahl + 1)); }
fehlerzahl=0

# --- Liste einlesen und Pfade prüfen ------------------------------------------------
# Ergebnis: Felder je Eintrag in parallelen Arrays, Rubriken in Reihenfolge.
quellen=() ziele=() titel=() sprachen=() rubrik_je=() arten=()
rubriken=() beschreibungen=()

lies_liste() {
  [[ -f $liste ]] || { echo "FEHLER: $liste fehlt" >&2; exit 1; }
  local nr=0 zeile rubrik="" q z t sp rest art
  declare -A gesehen=()
  while IFS= read -r zeile || [[ -n $zeile ]]; do
    nr=$((nr + 1))
    [[ -z ${zeile//[[:space:]]/} || $zeile == \#* ]] && continue
    if [[ $zeile =~ ^\[([^]|]+)\][[:space:]]*([^$'\t']*)$ ]]; then
      rubrik=${BASH_REMATCH[1]}
      rubriken+=("$rubrik")
      beschreibungen+=("${BASH_REMATCH[2]}")
      continue
    elif [[ $zeile == \[* ]]; then
      fehler "$liste:$nr: erwartet [Rubrik] Beschreibung"; continue
    fi
    IFS=$'\t' read -r q z t sp rest <<<"$zeile"
    local wo="$liste:$nr"
    if [[ -z $q || -z $z || -z $t || -n ${rest:-} ]]; then
      fehler "$wo: erwartet Quelle<TAB>Zielname<TAB>Titel[<TAB>Sprache]"; continue
    fi
    [[ -n $rubrik ]] || fehler "$wo: Eintrag vor der ersten [Rubrik]"
    local repo=$wurzel
    if [[ $q == tools:* ]]; then q=${q#tools:} repo=$werkzeuge; fi
    if [[ $q == /* || $q =~ (^|/)\.\.?(/|$) || $q == *//* ]]; then
      fehler "$wo: $q ist kein sauberer relativer Pfad"; continue
    fi
    [[ $repo == "$wurzel" ]] || q=$repo/$q
    # PDF: gebaut, mit .tex daneben. HTML: eigenständige Seite, im Git committet.
    case $q in
      *.pdf)
        art=pdf
        [[ -f ${q%.pdf}.tex ]] || fehler "$wo: zu $q gibt es keine .tex — nur gebaute PDFs dürfen hinaus" ;;
      *.html)
        art=html
        git -C "$repo" ls-files --error-unmatch -- "$q" >/dev/null 2>&1 \
          || fehler "$wo: $q ist nicht im Git — nur committete HTML-Seiten dürfen hinaus" ;;
      *) fehler "$wo: $q ist weder PDF noch HTML"; continue ;;
    esac
    [[ $z =~ ^[a-z0-9]+(-[a-z0-9]+)*\.$art$ ]] \
      || fehler "$wo: Zielname '$z' — nur Kleinbuchstaben, Ziffern, Bindestriche, .$art"
    [[ $z != index.$art ]] || fehler "$wo: Zielname index.$art ist reserviert"
    if [[ -n ${gesehen[$z]:-} ]]; then
      fehler "$wo: Zielname $z doppelt (auch Zeile ${gesehen[$z]})"
    fi
    gesehen[$z]=$nr
    quellen+=("$q") ziele+=("$z") titel+=("$t") sprachen+=("${sp:-$site_sprache}") rubrik_je+=("$rubrik") arten+=("$art")
  done <"$liste"
  [[ ${#quellen[@]} -gt 0 ]] || fehler "$liste nennt keine einzige Datei"
}

# --- Texte der Startseite -------------------------------------------------------------
konf=www/site.conf
extra=www/extra.html
lies_konf() {
  [[ -f $konf ]] || { echo "FEHLER: $konf fehlt (Texte der Startseite)" >&2; exit 1; }
  # shellcheck source=/dev/null
  source "./$konf"
  local v
  for v in site_lang site_titel site_url site_lede site_lizenz site_fuss site_sprache \
           site_seite site_seiten site_webseite site_datum; do
    [[ -n ${!v:-} ]] || fehler "$konf: $v fehlt"
  done
}

# --- gesperrte Wörter ---------------------------------------------------------------
sperrwoerter=()
lies_sperrwoerter() {
  local w liste_w
  # Dieselben Wörter wie beim Commit: .check-private des Repos, gelesen von check_private.py.
  liste_w=$("$werkzeuge/scripts/check_private.py" --print-words) || exit 1
  while IFS= read -r w; do
    [[ -n $w ]] && sperrwoerter+=("$w")
  done <<<"$liste_w"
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

# www/extra.html ist ein Fragment der Startseite: keine eigene CSP, aber dieselben Wörter
# und Pfade wie eine Seite, und keine eingebetteten Inhalte von fremden Servern.
pruefe_html_extra() {
  local m treffer
  m=$(muster)
  treffer=$(grep -inwE "$m" "$extra" || true)
  while IFS= read -r zeile; do
    [[ -n $zeile ]] && fehler "$extra, Zeile ${zeile%%:*}: ${zeile#*:}"
  done <<<"$treffer"
  treffer=$(grep -noiE "(/home/|sync/gh|<(script|img|iframe|link|style)\b)" "$extra" | head -5 || true)  # check_private: allow
  [[ -z $treffer ]] || fehler "$extra: nur Text und Links erlaubt: $(tr '\n' ' ' <<<"$treffer")"
}

pruefe() { if [[ $1 == *.html ]]; then pruefe_html "$1"; else pruefe_pdf "$1"; fi; }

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
  local ziel=$1 i r k s b lizenz
  lizenz=${site_lizenz//\{stand\}/$(date "$site_datum")}
  {
    cat <<KOPF
<!doctype html>
<html lang="$site_lang">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$(html "$site_titel")</title>
<link rel="canonical" href="$site_url">
<style>
  :root { --bg: #fdfcf9; --fg: #1d1d1b; --muted: #6b6a66; --link: #1f4e8c; --rule: #dcdad3; }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #18191b; --fg: #e8e6e1; --muted: #9c9a94; --link: #8fb4e8; --rule: #3a3b3e; }
  }
  html { background: var(--bg); color: var(--fg); }
  body { margin: 0; font-family: "Latin Modern Roman", "CMU Serif", serif; font-size: 1.125rem;
         line-height: 1.5; }
  main, footer { max-width: 44rem; margin: 0 auto; padding: 0 16px; }
  main { padding-top: 1.5rem; }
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
<main>
<h1>$(html "$site_titel")</h1>

<p>$site_lede</p>
KOPF
    for ((r = 0; r < ${#rubriken[@]}; r++)); do
      printf '\n<h2>%s</h2>\n' "$(html "${rubriken[r]}")"
      [[ -z ${beschreibungen[r]} ]] || printf '<p class="rubrik">%s</p>\n' "$(html "${beschreibungen[r]}")"
      printf '<ul>\n'
      for ((i = 0; i < ${#quellen[@]}; i++)); do
        [[ ${rubrik_je[i]} == "${rubriken[r]}" ]] || continue
        b=$(stat -c %s "$ziel/${ziele[i]}")
        if [[ ${arten[i]} == html ]]; then
          printf '  <li><a href="%s">%s</a> <span class="datei">%s, %s</span></li>\n' \
            "${ziele[i]}" "$(html "${titel[i]}")" "$site_webseite" "$(html "${sprachen[i]}")"
          continue
        fi
        s=$(pdfinfo "$ziel/${ziele[i]}" | awk '/^Pages:/{print $2}')
        k="$s $site_seite"; ((s == 1)) || k="$s $site_seiten"
        printf '  <li><a href="%s">%s</a> <span class="datei">PDF, %s, %s, %s</span></li>\n' \
          "${ziele[i]}" "$(html "${titel[i]}")" "$(html "${sprachen[i]}")" "$k" "$(groesse "$b")"
      done
      printf '</ul>\n'
    done
    [[ ! -f $extra ]] || { printf '\n'; cat "$extra"; }
    cat <<FUSS

<p class="stand">$lizenz</p>
</main>

<footer>
<p>$site_fuss</p>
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
  *) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac

lies_konf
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
  done
  [[ ! -f $extra ]] || pruefe_html_extra
  if ((fehlerzahl > 0)); then
    echo "Abbruch: $fehlerzahl Fund(e). Nichts veröffentlicht." >&2; exit 1
  fi
  echo "Geprüft: ${#quellen[@]} Einträge, keine gesperrten Wörter (${#sperrwoerter[@]}), keine privaten Metadaten."
  [[ $befehl == check ]] && exit 0
else
  for ((i = 0; i < ${#quellen[@]}; i++)); do
    [[ -f ${quellen[i]} ]] || fehler "${quellen[i]} fehlt — erst bauen und committen"
    [[ ${arten[i]} != html ]] || pruefe_html_fremd "${quellen[i]}"
  done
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
echo "Bereitgestellt in $ziel/: ${#quellen[@]} Einträge und index.html ($site_lang)."
