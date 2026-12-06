#!/usr/bin/env python3
"""Schreibt die Lernkarten zum Ausschneiden aus den Lernkarten-Faltblättern.

  python3 flashcards/cut_out.py

Je Sprache (de, en, sw): liest jedes Faltblatt basics/*/flashcards-*.<sprache>.tex, nimmt
jede Karte der Klassen G bis 6 (mit 5* und 6*) wörtlich und schreibt sie, je mit ihrem
Merkblatt, nach flashcards/cut-out/flashcards-cut-out.<sprache>.tex; die Lehrerkarten
(Klasse L) ebenso nach teacher-cards-cut-out.<sprache>.tex daneben. Das Layout steht in
lib/karteikarten.tex. Nach jeder Änderung an einer Karte neu laufen lassen, dann
mit make bauen.
"""
import pathlib
import re
import sys

sys.dont_write_bytecode = True  # kein __pycache__ neben ids.py

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ids import WURZEL, karten, klammer  # noqa: E402

GRUNDLAGEN = WURZEL / "basics"
KLASSEN_SCHUELER = {"G", "5", "5*", "6", "6*"}

# Je Sprache: Kopfzeilen der erzeugten Dateien, das Sammelblatt mit seinen
# Zwischenüberschriften (\thema) und den Ordnern ihrer Merkblätter, Faltblätter, deren
# Merkblatt nicht im selben Ordner liegt, und Ordner ohne Merkblatt mit ihrer Überschrift.
SPRACHEN = {
    "de": {
        "art": ("Lernkarten", "Lehrerkarten"),
        "sammelblatt": "flashcards-basics.de.tex",
        "ordner_fuer_thema": {
            "Einheiten umwandeln": "unit-conversion",
            "Schriftlich plus und minus": "column-addition-subtraction",
            "Schriftlich mal": "long-multiplication",
            "Schriftlich teilen": "long-division",
        },
        "ordner_fuer_blatt": {"flashcards-terms.de.tex": "order-of-operations"},
        "titel_ohne_merkblatt": {"learning": "Wie Lernen funktioniert"},
    },
    "en": {
        "art": ("Flashcards", "Teacher cards"),
        "sammelblatt": "flashcards-basics.en.tex",
        "ordner_fuer_thema": {
            "Converting units": "unit-conversion",
            "Column addition and subtraction": "column-addition-subtraction",
            "Long multiplication": "long-multiplication",
            "Long division": "long-division",
        },
        "ordner_fuer_blatt": {"flashcards-terms.en.tex": "order-of-operations"},
        "titel_ohne_merkblatt": {"learning": "How Learning Works"},
    },
    "sw": {
        "art": ("Kadi za kujifunzia", "Kadi za walimu"),
        "sammelblatt": "flashcards-basics.sw.tex",
        "ordner_fuer_thema": {
            "Kubadilisha vipimo": "unit-conversion",
            "Kujumlisha na kutoa kwa safu": "column-addition-subtraction",
            "Kuzidisha kwa safu": "long-multiplication",
            "Kugawanya kwa njia ndefu": "long-division",
        },
        "ordner_fuer_blatt": {"flashcards-terms.sw.tex": "order-of-operations"},
        "titel_ohne_merkblatt": {"learning": "Jinsi kujifunza kunavyofanya kazi"},
    },
}

# Präambelzeilen des Faltblatts, die zum Faltblatt-Layout gehören, und die Begriffsliste,
# die jedes Swahili-Faltblatt lädt: Sie kommt einmal in den Kopf.
NICHT_UEBERNEHMEN = re.compile(r"\s*\\(kartenluft|renewcommand\{\\arraystretch\}|input\{begriffe\})")


def merkblatt_titel(ordner, sprache):
    """Titel des Merkblatts in diesem Ordner und dieser Sprache, aus seiner Überschrift."""
    ohne = SPRACHEN[sprache]["titel_ohne_merkblatt"]
    if ordner in ohne:
        return ohne[ordner]
    for pfad in sorted((GRUNDLAGEN / ordner).glob("*.tex")):
        if pfad.name.startswith(("flashcards-", "exercise-")) or not pfad.name.endswith(f".{sprache}.tex"):
            continue
        text = pfad.read_text(encoding="utf-8")
        treffer = re.search(r"\\LARGE\\bfseries ([^}]*)\}", text) or \
            re.search(r"\\blattkopf\{([^}]*)\}", text)
        if treffer:
            return treffer.group(1).strip()
    raise SystemExit(f"Kein Merkblatt in {ordner}")


def praeambel(text):
    kopf = text.split(r"\begin{document}", 1)[0]
    if r"\input{lernkarten}" not in kopf:
        return ""
    rest = kopf.split(r"\input{lernkarten}", 1)[1].splitlines()
    return "\n".join(z for z in rest if z.strip() and not NICHT_UEBERNEHMEN.match(z))


def themen(text):
    return [(t.start(), text[t.end():klammer(text, t.end() - 1) - 1])
            for t in re.finditer(r"\\thema\{", text)]


def karten_mit_text(text):
    """(Start, ID, Klasse, wörtlicher \\karte-Aufruf) je Karte."""
    for start, ende, kid, klasse, _ in karten(text):
        auf = start - 1                       # '{' der ID
        zu = klammer(text, auf)               # hinter der ID
        zu = klammer(text, zu)                # hinter der Klasse
        zu = klammer(text, zu)                # hinter der Frage
        zu = klammer(text, zu)                # hinter der Antwort
        yield start, kid, klasse, text[auf - len("\\karte"):zu]


def schreiben(ziel, klassen, art, sprache):
    sp = SPRACHEN[sprache]
    blaetter = []
    for pfad in sorted(GRUNDLAGEN.glob(f"*/flashcards-*.{sprache}.tex")):
        text = pfad.read_text(encoding="utf-8")
        liste = list(karten_mit_text(text))
        if liste:
            blaetter.append((min(k[1] for k in liste), pfad, text, liste))
    blaetter.sort()

    teile, praeambeln, anzahl = [], [], 0
    for _, pfad, text, liste in blaetter:
        rel = pfad.relative_to(WURZEL).as_posix()
        p = praeambel(text)
        if p:
            praeambeln.append(f"% aus {rel}\n{p}")
        zwischen = themen(text)
        teile.append(f"\n% ---- {rel}")
        aktuell = None
        for start, kid, klasse, aufruf in liste:
            if klasse not in klassen:
                continue
            if pfad.name == sp["sammelblatt"]:
                thema = [t for s, t in zwischen if s < start][-1]
                ordner = sp["ordner_fuer_thema"][thema]
            else:
                ordner = sp["ordner_fuer_blatt"].get(pfad.name, pfad.parent.name)
            titel = merkblatt_titel(ordner, sprache)
            if titel != aktuell:
                teile.append(f"\\merkblatt{{{titel}}}")
                aktuell = titel
            teile.append(aufruf)
            anzahl += 1

    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(
        f"% {art} zum Ausschneiden, A7 beidseitig. ERZEUGT von\n"
        "% flashcards/cut_out.py aus den Lernkarten-Faltblättern; nicht von Hand\n"
        "% ändern, sondern die Faltblätter und dann das Skript neu laufen lassen.\n"
        "\\documentclass[11pt]{article}\n"
        "\\input{praeambel}\n"
        "\\input{karteikarten}\n"
        + ("\\usepackage{longtable}\n\\input{begriffe}\n" if sprache == "sw" else "")
        + "\n".join(praeambeln) + "\n\n"
        "\\begin{document}\n"
        + "\n".join(teile) + "\n\n"
        "\\end{document}\n",
        encoding="utf-8")
    print(f"{anzahl} Karten nach {ziel.relative_to(WURZEL)}")


def main():
    for sprache, sp in SPRACHEN.items():
        schueler, lehrer = sp["art"]
        schreiben(WURZEL / f"flashcards/cut-out/flashcards-cut-out.{sprache}.tex",
                  KLASSEN_SCHUELER, schueler, sprache)
        schreiben(WURZEL / f"flashcards/cut-out/teacher-cards-cut-out.{sprache}.tex",
                  {"L"}, lehrer, sprache)


if __name__ == "__main__":
    main()
