#!/usr/bin/env python3
"""Schreibt die Lernkarten zum Ausschneiden aus den Lernkarten-Faltblättern.

  python3 flashcards/cut_out.py
  python3 flashcards/cut_out.py --out DATEI.sw.tex [--school vtc] [--grade I]
                                [--weeks 4-7] [--topic fractions]

Sprache und Schulart des Repos stehen in learning-tools.conf (sprache=…, schulart=…;
NgarumaVTC/math: sw und vtc), sonst de und gymnasium. Dateien in der Sprache des Repos
tragen keine Sprachendung, die übrigen .sw, .en oder .de.

Ohne Schalter: Je Sprache (de, sw) liest es jedes Faltblatt basics/*/flashcards-*[.<sprache>].tex,
nimmt jede Karte für Lernende (Gymnasium: Klasse G bis 6 mit 5* und 6*; VTC: Level I bis III)
wörtlich und schreibt sie, je mit ihrem Merkblatt, nach
flashcards/cut-out/flashcards-cut-out[.<sprache>].tex; die Lehrerkarten (Stufe L) ebenso nach
teacher-cards-cut-out[.<sprache>].tex daneben. Das
Layout steht in tex/karteikarten.tex (A7, acht je Bogen). Nach jeder
Änderung an einer Karte neu laufen lassen, dann mit make bauen.

Mit --out: ein Auswahlblatt nach DATEI, die Sprache aus deren Endung (.sw.tex; ohne: de).
Ausgewählt wird über flashcards/schedule.tsv (Schulart, Stufe, Woche; eine Woche 4-7 zählt,
wenn sie den gesuchten Bereich berührt) und flashcards/cards.tsv (Thema). Die Karten
zeigen dann die Stufe dieser Schulart. Vorgabe für --school ist die Schulart des Repos.
"""
import pathlib
import re
import sys

sys.dont_write_bytecode = True  # kein __pycache__ neben ids.py

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import argparse  # noqa: E402

from ids import WURZEL, karten, konf, lies_cards, lies_schedule, schluessel  # noqa: E402

GRUNDLAGEN = WURZEL / "basics"
SCHULART = konf("schulart", "gymnasium")
SPRACHE_OHNE_ENDUNG = konf("sprache", "de")
# Stufen der Karten für Lernende je Schulart; L heißt überall Lehrerkarte.
KLASSEN_SCHUELER = {"gymnasium": {"G", "5", "5*", "6", "6*"}, "vtc": {"I", "II", "III"}}

# Je Sprache: Kopfzeilen der erzeugten Dateien und Themen ohne Merkblatt mit ihrer
# Überschrift. Das Thema jeder Karte (= Ordner ihres Merkblatts) steht in cards.tsv.
SPRACHEN = {
    "de": {
        "art": ("Lernkarten", "Lehrerkarten"),
        "titel_ohne_merkblatt": {"learning": "Wie Lernen funktioniert"},
    },
    "sw": {
        "art": ("Kadi za kujifunzia", "Kadi za walimu"),
        # benchmarks: bis es das Merkblatt auf Kiswahili gibt.
        "titel_ohne_merkblatt": {"learning": "Jinsi kujifunza kunavyofanya kazi",
                                 "benchmarks": "Urefu gani? Uzani gani?"},
    },
}

def endung(sprache):
    """Sprachendung im Dateinamen: die Sprache des Repos hat keine."""
    return "" if sprache == SPRACHE_OHNE_ENDUNG else f".{sprache}"


def sprache_von(name):
    """Sprache aus einem Dateinamen wie blatt.sw.tex oder blatt.tex."""
    teile = name.split(".")
    if len(teile) > 2 and teile[-2] in ("de", "en", "sw"):
        return teile[-2]
    return SPRACHE_OHNE_ENDUNG


def faltblaetter(muster, sprache):
    """Dateien nach muster (ohne .tex) in dieser Sprache, sortiert."""
    return sorted(p for p in GRUNDLAGEN.glob(f"{muster}*.tex") if sprache_von(p.name) == sprache)


# Präambelzeilen des Faltblatts, die zum Faltblatt-Layout gehören, und die Begriffsliste,
# die jedes Swahili-Faltblatt lädt: Sie kommt einmal in den Kopf.
NICHT_UEBERNEHMEN = re.compile(r"\s*\\(kartenluft|renewcommand\{\\arraystretch\}|input\{begriffe\})")


def merkblatt_titel(ordner, sprache):
    """Titel des Merkblatts in diesem Ordner und dieser Sprache, aus seiner Überschrift."""
    ohne = SPRACHEN[sprache]["titel_ohne_merkblatt"]
    if ordner in ohne:
        return ohne[ordner]
    for pfad in sorted((GRUNDLAGEN / ordner).glob("*.tex")):
        if pfad.name.startswith(("flashcards-", "exercise-")) or sprache_von(pfad.name) != sprache:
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


def karten_mit_text(text):
    """(ID, wörtlicher \\karte-Aufruf) je Karte."""
    for start, _, kid, _, ende in karten(text):
        yield kid, text[start - 1 - len("\\karte"):ende]


def wochen(text):
    """'4-7' -> (4, 7), '12' -> (12, 12), '' -> None"""
    if not text:
        return None
    a, _, b = text.partition("-")
    return int(a), int(b or a)


def auswahl(schulart=SCHULART, stufen=None, woche=None, themen=None):
    """Prüffunktion je Karten-ID nach Schulart, Stufen, Wochenbereich und Themen."""
    cards, plan = lies_cards(), lies_schedule()

    def passt(kid):
        z = plan.get((kid, schulart))
        if z is None or (stufen and z["Stufe"] not in stufen):
            return False
        if woche:
            w = wochen(z["Woche"])
            if w is None or w[1] < woche[0] or w[0] > woche[1]:
                return False
        return not themen or cards[kid]["Thema"] in themen
    return passt


def schreiben(ziel, passt, art, sprache, schulart=SCHULART):
    cards = lies_cards()
    blaetter = []
    for pfad in faltblaetter("*/flashcards-", sprache):
        text = pfad.read_text(encoding="utf-8")
        liste = list(karten_mit_text(text))
        if liste:
            blaetter.append((min(schluessel(k[0]) for k in liste), pfad, text, liste))
    blaetter.sort(key=lambda b: b[0])

    teile, praeambeln, anzahl = [], [], 0
    for _, pfad, text, liste in blaetter:
        rel = pfad.relative_to(WURZEL).as_posix()
        p = praeambel(text)
        if p:
            praeambeln.append(f"% aus {rel}\n{p}")
        teile.append(f"\n% ---- {rel}")
        aktuell = None
        for kid, aufruf in liste:
            if not passt(kid):
                continue
            titel = merkblatt_titel(cards[kid]["Thema"], sprache)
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
        + (f"\\kartenschulart{{{schulart}}}\n" if schulart != "gymnasium" else "")
        + ("\\usepackage{longtable}\n\\input{begriffe}\n" if sprache == "sw" else "")
        + "\n".join(praeambeln) + "\n\n"
        "\\begin{document}\n"
        + "\n".join(teile) + "\n\n"
        "\\end{document}\n",
        encoding="utf-8")
    print(f"{anzahl} Karten nach {ziel.relative_to(WURZEL)}")


def main(argumente):
    a = argparse.ArgumentParser(description="Lernkarten zum Ausschneiden")
    a.add_argument("--out", help="Auswahlblatt, Sprache aus der Endung (ohne: die des Repos)")
    a.add_argument("--school", default=SCHULART, help="gymnasium oder vtc")
    a.add_argument("--grade", help="Stufen, durch Komma getrennt: 6 oder G,5,6 oder I")
    a.add_argument("--weeks", help="Woche oder Bereich: 12 oder 4-7")
    a.add_argument("--topic", help="Themen (Ordner in basics/), durch Komma getrennt")
    s = a.parse_args(argumente)

    if s.out:
        ziel = pathlib.Path(s.out).resolve()
        sprache = sprache_von(ziel.name)
        passt = auswahl(s.school, s.grade and set(s.grade.split(",")),
                        s.weeks and wochen(s.weeks), s.topic and set(s.topic.split(",")))
        schreiben(ziel, passt, SPRACHEN[sprache]["art"][0], sprache, s.school)
        return
    if any([s.grade, s.weeks, s.topic, s.school != SCHULART]):
        a.error("Auswahl nur zusammen mit --out")

    schueler_karten = auswahl(stufen=KLASSEN_SCHUELER[SCHULART])
    for sprache, sp in SPRACHEN.items():
        # Nur Sprachen, in denen das Repo Faltblätter hat (mathe: de, NgarumaVTC/math: sw).
        if not faltblaetter("*/flashcards-", sprache):
            continue
        schueler, lehrer = sp["art"]
        schreiben(WURZEL / f"flashcards/cut-out/flashcards-cut-out{endung(sprache)}.tex",
                  schueler_karten, schueler, sprache)
        schreiben(WURZEL / f"flashcards/cut-out/teacher-cards-cut-out{endung(sprache)}.tex",
                  auswahl(stufen={"L"}), lehrer, sprache)


if __name__ == "__main__":
    main(sys.argv[1:])
