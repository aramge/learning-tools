#!/usr/bin/env python3
"""Vergibt und prüft die Karten-IDs (K0001, K0002, …) für das ganze Repo.

  python3 flashcards/ids.py            fehlende IDs eintragen, Register schreiben
  python3 flashcards/ids.py --check      nur prüfen, nichts ändern
  python3 flashcards/ids.py a.tex …    fehlende IDs in dieser Dateireihenfolge

IDs vergeben nur die deutschen Quellen. Eine Übersetzung (….en.tex, ….sw.tex) trägt die ID
ihrer deutschen Karte; geprüft wird, dass es sie gibt und die Klasse gleich ist. Vokabelkarten
aus der Begriffsliste (\\wortkarten) haben keine ID und werden hier nicht gezählt.

Eine neue Karte steht in der Quelle als \\karte{}{6}{Frage}{Antwort}: die ID leer, die Klasse
von Hand (G oder 5 bis 13, mit Stern, wenn das Thema in keinem Lehrplan steht; L für Lehrerkarten). Die ID steht
danach fest in der Quelle und bleibt, auch wenn die Karte umzieht. Das Register hält jede je vergebene
ID fest: Eine Karte, die aus den Quellen verschwindet, wird „eingezogen“, ihre Nummer aber
nie wieder vergeben.
"""
import csv
import pathlib
import re
import sys

WURZEL = pathlib.Path(__file__).resolve().parents[1]
REGISTER = WURZEL / "flashcards/register.tsv"
ID_MUSTER = re.compile(r"K\d{4}\Z")
KLASSE_MUSTER = re.compile(r"((G|[5-9]|1[0-3])\*?|L)\Z")
KOPF = ["ID", "Klasse", "Status", "Datei", "Frage"]
UEBERSETZT = (".en.tex", ".sw.tex")


def alle_tex():
    for pfad in sorted(WURZEL.rglob("*.tex")):
        rel = pfad.relative_to(WURZEL).as_posix()
        # cut-out/ ist aus den Faltblättern erzeugt (cut_out.py), keine Quelle.
        if rel.startswith(("lib/", ".git/", "build/", "flashcards/cut-out/")):
            continue
        if "\\karte{" in pfad.read_text(encoding="utf-8"):
            yield pfad


def quellen():
    """Die deutschen Quellen: nur sie vergeben IDs."""
    return [p for p in alle_tex() if not p.name.endswith(UEBERSETZT)]


def uebersetzungen():
    """Übersetzungen: tragen die IDs ihrer deutschen Karten, vergeben keine eigenen."""
    return [p for p in alle_tex() if p.name.endswith(UEBERSETZT)]


def pruefe_uebersetzungen(klasse_je_id):
    """Jede Karte einer Übersetzung braucht eine ID, die es deutsch gibt, mit derselben Klasse."""
    fehler = []
    for pfad in uebersetzungen():
        rel = pfad.relative_to(WURZEL).as_posix()
        for _, _, kid, klasse, _ in karten(pfad.read_text(encoding="utf-8")):
            if not kid:
                fehler.append(f"{rel}: Karte ohne ID — Übersetzungen tragen die ID der deutschen Karte")
            elif kid not in klasse_je_id:
                fehler.append(f"{rel}: {kid} gibt es deutsch nicht")
            elif klasse != klasse_je_id[kid]:
                fehler.append(f"{rel}: {kid} hat Klasse {klasse!r}, deutsch {klasse_je_id[kid]!r}")
    return fehler


def klammer(text, start):
    """Index hinter der Klammer, die bei text[start] == '{' beginnt."""
    tiefe = 0
    i = start
    while i < len(text):
        z = text[i]
        if z == "\\":
            i += 2
            continue
        if z == "{":
            tiefe += 1
        elif z == "}":
            tiefe -= 1
            if tiefe == 0:
                return i + 1
        i += 1
    raise ValueError("Klammer nicht geschlossen")


def karten(text):
    """Liefert (Start der ID, Ende der ID, ID, Klasse, Frage) je Karte außerhalb von Kommentaren."""
    for treffer in re.finditer(r"\\karte\{", text):
        zeile = text[text.rfind("\n", 0, treffer.start()) + 1 : treffer.start()]
        if "%" in zeile.replace("\\%", ""):
            continue
        auf = treffer.end() - 1
        zu = klammer(text, auf)
        if text[zu] != "{":
            raise ValueError("Karte ohne Klasse: " + text[auf:zu])
        klasse_zu = klammer(text, zu)
        if text[klasse_zu] != "{":
            raise ValueError("Karte ohne Frage: " + text[auf:klasse_zu])
        frage_zu = klammer(text, klasse_zu)
        yield (auf + 1, zu - 1, text[auf + 1 : zu - 1], text[zu + 1 : klasse_zu - 1],
               text[klasse_zu + 1 : frage_zu - 1])


def lies_register():
    if not REGISTER.exists():
        return {}
    with REGISTER.open(encoding="utf-8", newline="") as f:
        return {z["ID"]: z for z in csv.DictReader(f, delimiter="\t")}


def main(argumente):
    pruefen = "--check" in argumente
    zuerst = [(WURZEL / a).resolve() if not pathlib.Path(a).is_absolute() else pathlib.Path(a)
              for a in argumente if a != "--check"]
    alle = list(quellen())
    reihenfolge = [p for p in zuerst if p in alle] + [p for p in alle if p not in zuerst]

    register = lies_register()
    gesehen = {}
    klasse_je_id = {}
    fehler = []
    fehlend = 0
    for pfad in reihenfolge:
        rel = pfad.relative_to(WURZEL).as_posix()
        for _, _, kid, klasse, _ in karten(pfad.read_text(encoding="utf-8")):
            if not KLASSE_MUSTER.match(klasse):
                fehler.append(f"{rel}: {kid or 'neue Karte'} hat keine gültige Klasse: {klasse!r}")
            if not kid:
                fehlend += 1
            elif not ID_MUSTER.match(kid):
                fehler.append(f"{rel}: ungültige ID {kid!r}")
            elif kid in gesehen:
                fehler.append(f"{kid} doppelt: {gesehen[kid]} und {rel}")
            else:
                gesehen[kid] = rel
                klasse_je_id[kid] = klasse
    fehler += pruefe_uebersetzungen(klasse_je_id)
    if fehler:
        print("\n".join(fehler), file=sys.stderr)
        return 1
    if pruefen:
        unbekannt = sorted(set(gesehen) - set(register))
        for kid in unbekannt:
            print(f"{kid} fehlt im Register", file=sys.stderr)
        if fehlend:
            print(f"{fehlend} Karten ohne ID", file=sys.stderr)
        if fehlend or unbekannt:
            return 1
        print(f"{len(gesehen)} Karten, alle IDs eindeutig; "
              f"{len(uebersetzungen())} Übersetzungen passen dazu.")
        return 0

    naechste = max((int(k[1:]) for k in set(gesehen) | set(register)), default=0) + 1
    aktuell = {}
    for pfad in reihenfolge:
        rel = pfad.relative_to(WURZEL).as_posix()
        text = pfad.read_text(encoding="utf-8")
        teile, pos = [], 0
        for start, ende, kid, klasse, frage in karten(text):
            if not kid:
                kid = f"K{naechste:04d}"
                naechste += 1
            teile += [text[pos:start], kid]
            pos = ende
            aktuell[kid] = {"ID": kid, "Klasse": klasse, "Status": "aktiv", "Datei": rel,
                            "Frage": " ".join(frage.split())}
        neu = "".join(teile) + text[pos:]
        if neu != text:
            pfad.write_text(neu, encoding="utf-8")

    for kid, zeile in register.items():
        if kid not in aktuell:
            aktuell[kid] = {**zeile, "Status": "eingezogen"}
    with REGISTER.open("w", encoding="utf-8", newline="") as f:
        schreiber = csv.DictWriter(f, KOPF, delimiter="\t", lineterminator="\n")
        schreiber.writeheader()
        for kid in sorted(aktuell):
            schreiber.writerow(aktuell[kid])
    aktiv = sum(z["Status"] == "aktiv" for z in aktuell.values())
    print(f"{aktiv} aktive Karten, nächste freie ID: K{naechste:04d}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
