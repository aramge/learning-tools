#!/usr/bin/env python3
"""Schreibt die Lernkarten zum Ausschneiden aus den Lernkarten-Faltblättern.

  python3 flashcards/cut_out.py

Liest jedes Faltblatt basics/*/flashcards-*.tex, nimmt jede Karte der Klassen G
bis 6 (mit 5* und 6*) wörtlich und schreibt sie, je mit ihrem Merkblatt, nach
flashcards/cut-out/flashcards-cut-out.de.tex; die Lehrerkarten (Klasse L)
ebenso nach teacher-cards-cut-out.de.tex daneben. Das Layout steht in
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
# Ziel, Klassen, Beschreibung im Kopf der erzeugten Datei.
KARTENBLAETTER = [
    (WURZEL / "flashcards/cut-out/flashcards-cut-out.de.tex",
     {"G", "5", "5*", "6", "6*"}, "Lernkarten"),
    (WURZEL / "flashcards/cut-out/teacher-cards-cut-out.de.tex",
     {"L"}, "Lehrerkarten"),
]

# Faltblätter, deren Merkblatt nicht im selben Ordner liegt.
ORDNER_FUER_BLATT = {
    "flashcards-terms.de.tex": "order-of-operations",
}
# Sammelblatt: Merkblatt je Zwischenüberschrift (\thema).
ORDNER_FUER_THEMA = {
    "Einheiten umwandeln": "unit-conversion",
    "Schriftlich plus und minus": "column-addition-subtraction",
    "Schriftlich mal": "long-multiplication",
    "Schriftlich teilen": "long-division",
}
SAMMELBLATT = "flashcards-basics.de.tex"
# Ordner ohne Merkblatt: Überschrift auf den Karten.
TITEL_OHNE_MERKBLATT = {
    "learning": "Wie Lernen funktioniert",
}

# Präambelzeilen des Faltblatts, die zum Faltblatt-Layout gehören.
NICHT_UEBERNEHMEN = re.compile(r"\s*\\(kartenluft|renewcommand\{\\arraystretch\})")


def merkblatt_titel(ordner):
    """Titel des Merkblatts in diesem Ordner, aus seiner Überschrift."""
    if ordner in TITEL_OHNE_MERKBLATT:
        return TITEL_OHNE_MERKBLATT[ordner]
    for pfad in sorted((GRUNDLAGEN / ordner).glob("*.tex")):
        if pfad.name.startswith(("flashcards-", "exercise-")) or not pfad.name.endswith(".de.tex"):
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


def schreiben(ziel, klassen, art):
    blaetter = []
    for pfad in sorted(GRUNDLAGEN.glob("*/flashcards-*.de.tex")):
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
            if pfad.name == SAMMELBLATT:
                thema = [t for s, t in zwischen if s < start][-1]
                ordner = ORDNER_FUER_THEMA[thema]
            else:
                ordner = ORDNER_FUER_BLATT.get(pfad.name, pfad.parent.name)
            titel = merkblatt_titel(ordner)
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
        + "\n".join(praeambeln) + "\n\n"
        "\\begin{document}\n"
        + "\n".join(teile) + "\n\n"
        "\\end{document}\n",
        encoding="utf-8")
    print(f"{anzahl} Karten nach {ziel.relative_to(WURZEL)}")


def main():
    for ziel, klassen, art in KARTENBLAETTER:
        schreiben(ziel, klassen, art)


if __name__ == "__main__":
    main()
