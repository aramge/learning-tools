#!/usr/bin/env python3
"""Vergibt und prüft die Karten-IDs (K0001, K0002, …, Nachträge K0109.1) und die Tabellen.

  python3 flashcards/ids.py            fehlende IDs eintragen, Tabellen nachführen
  python3 flashcards/ids.py --check      nur prüfen, nichts ändern
  python3 flashcards/ids.py a.tex …    fehlende IDs in dieser Dateireihenfolge

Eine Karte steht in ihrem Faltblatt als \\karte{ID}{Frage}{Antwort}. Ihre Attribute stehen in
zwei Tabellen daneben:

  flashcards/cards.tsv     je Karte: Fach, Leitidee, Thema (von Hand), Status, Datei, Frage
                           (vom Skript)
  flashcards/schedule.tsv  je Karte und Schulart: Stufe, Modul, Woche (von Hand)

Neue Karte: \\karte{}{Frage}{Antwort} bekommt die nächste freie Nummer. Nachtrag hinter einer
bestehenden Karte: \\karte{K0109.}{Frage}{Antwort} bekommt die nächste freie Nummer
K0109.1, K0109.2, …; ebenso K0109.1. → K0109.1.1. Die neue Karte übernimmt Fach, Leitidee,
Thema und ihre Zeilen in schedule.tsv von der Karte davor (bei einem Nachtrag von der Karte,
hinter der sie steht); das Skript nennt sie, damit man die Werte prüft.

IDs vergeben die Quellen. Eine Übersetzung — eine Datei, deren erste Zeile mit
„% translation-of:“ beginnt — trägt die ID ihrer Vorlage; geprüft wird, dass es sie gibt.
Seit 23.12.2026 hat jedes Repo seine eigene Kartenliste: aramge/mathe (deutsch),
NgarumaVTC/math (englisch mit Swahili). Vokabelkarten aus der Begriffsliste
(\\wortkarten) haben keine ID und werden hier nicht gezählt. Eine Karte, die aus den Quellen
verschwindet, wird „eingezogen“, ihre Nummer aber nie wieder vergeben.
"""
import csv
import pathlib
import re
import subprocess
import sys

# Das Skript liegt in learning-tools; Wurzel ist das Repo, aus dem es aufgerufen wird.
WURZEL = pathlib.Path(subprocess.run(["git", "rev-parse", "--show-toplevel"],
                                     capture_output=True, text=True, check=True).stdout.strip())
CARDS = WURZEL / "flashcards/cards.tsv"
SCHEDULE = WURZEL / "flashcards/schedule.tsv"
GLOSSAR = WURZEL / "basics/glossary/glossary.tsv"
KOPF_CARDS = ["ID", "Fach", "Leitidee", "Thema", "Status", "Datei", "Frage"]
KOPF_SCHEDULE = ["ID", "Schulart", "Stufe", "Modul", "Woche"]

ID_MUSTER = re.compile(r"K\d{4}(\.[1-9]\d*)*\Z")
NACHTRAG_MUSTER = re.compile(r"(K\d{4}(\.[1-9]\d*)*)\.\Z")
LEITIDEEN = {"", "L1", "L2", "L3", "L4", "L5"}
# Stufe je Schulart: Gymnasium G (Grundschule) oder 5 bis 13, mit Stern, wenn das Thema in
# keinem Lehrplan steht, L für Lehrerkarten; VTC das Level der Ausbildung (VETA, NVA).
STUFE_MUSTER = {
    "gymnasium": re.compile(r"((G|[5-9]|1[0-3])\*?|L)\Z"),
    "vtc": re.compile(r"(I|II|III|L)\Z"),
}
MODUL_MUSTER = re.compile(r"(MATH \d\d)?\Z")
WOCHE_MUSTER = re.compile(r"(\d+(-\d+)?)?\Z")
UEBERSETZT = "% translation-of:"
KONF = WURZEL / "learning-tools.conf"


def konf(schluessel, vorgabe):
    """Wert aus learning-tools.conf im Repo (Zeilen schluessel=wert), sonst vorgabe.

    sprache= gilt für Dateien ohne Sprachendung, schulart= für die Lernkarten.
    """
    if KONF.is_file():
        for zeile in KONF.read_text(encoding="utf-8").splitlines():
            k, _, w = zeile.partition("=")
            if k.strip() == schluessel and not zeile.lstrip().startswith("#"):
                return w.strip()
    return vorgabe


def ist_uebersetzung(pfad):
    with pfad.open(encoding="utf-8") as f:
        for zeile in f:
            if zeile.strip():
                return zeile.startswith(UEBERSETZT)
    return False


def schluessel(kid):
    """Sortierschlüssel: K0109 < K0109.1 < K0109.2 < K0109.10 < K0110."""
    return tuple(int(t) for t in kid[1:].split("."))


def alle_tex():
    for pfad in sorted(WURZEL.rglob("*.tex")):
        rel = pfad.relative_to(WURZEL).as_posix()
        # cut-out/ ist aus den Faltblättern erzeugt (cut_out.py), keine Quelle.
        if rel.startswith(("lib/", ".git/", "build/", "flashcards/cut-out/")):
            continue
        if "\\karte{" in pfad.read_text(encoding="utf-8"):
            yield pfad


def quellen():
    """Die Quellen: nur sie vergeben IDs."""
    return [p for p in alle_tex() if not ist_uebersetzung(p)]


def uebersetzungen():
    """Übersetzungen: tragen die IDs ihrer Vorlagen, vergeben keine eigenen."""
    return [p for p in alle_tex() if ist_uebersetzung(p)]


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
    """Liefert (Start der ID, Ende der ID, ID, Frage, Ende der Karte) je Karte außerhalb von
    Kommentaren. \\karte{ID}{Frage}{Antwort}."""
    for treffer in re.finditer(r"\\karte\{", text):
        zeile = text[text.rfind("\n", 0, treffer.start()) + 1 : treffer.start()]
        if "%" in zeile.replace("\\%", ""):
            continue
        auf = treffer.end() - 1
        zu = klammer(text, auf)
        if text[zu] != "{":
            raise ValueError("Karte ohne Frage: " + text[auf:zu])
        frage_zu = klammer(text, zu)
        if text[frage_zu] != "{":
            raise ValueError("Karte ohne Antwort: " + text[auf:frage_zu])
        ende = klammer(text, frage_zu)
        yield (auf + 1, zu - 1, text[auf + 1 : zu - 1], text[zu + 1 : frage_zu - 1], ende)


def lies_tsv(pfad):
    if not pfad.exists():
        return []
    with pfad.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def schreib_tsv(pfad, kopf, zeilen):
    with pfad.open("w", encoding="utf-8", newline="") as f:
        schreiber = csv.DictWriter(f, kopf, delimiter="\t", lineterminator="\n")
        schreiber.writeheader()
        schreiber.writerows(zeilen)


def lies_cards():
    return {z["ID"]: z for z in lies_tsv(CARDS)}


def lies_schedule():
    """{(ID, Schulart): Zeile}"""
    return {(z["ID"], z["Schulart"]): z for z in lies_tsv(SCHEDULE)}


def pruefe_tabellen(cards, schedule, aktiv):
    fehler = []
    faecher = {z["id"] for z in lies_tsv(GLOSSAR)}
    themen = {p.name for p in (WURZEL / "basics").iterdir() if p.is_dir()}
    for kid, z in cards.items():
        if not ID_MUSTER.match(kid):
            fehler.append(f"cards.tsv: ungültige ID {kid!r}")
        if z["Fach"] not in faecher:
            fehler.append(f"cards.tsv: {kid}: Fach {z['Fach']!r} steht nicht in der Begriffsliste")
        if z["Leitidee"] not in LEITIDEEN:
            fehler.append(f"cards.tsv: {kid}: Leitidee {z['Leitidee']!r}, erlaubt L1 bis L5 oder leer")
        if z["Thema"] not in themen:
            fehler.append(f"cards.tsv: {kid}: Thema {z['Thema']!r} ist kein Ordner in basics/")
        if z["Status"] not in ("aktiv", "eingezogen"):
            fehler.append(f"cards.tsv: {kid}: Status {z['Status']!r}")
    for (kid, schulart), z in schedule.items():
        if kid not in cards:
            fehler.append(f"schedule.tsv: {kid} fehlt in cards.tsv")
        if schulart not in STUFE_MUSTER:
            fehler.append(f"schedule.tsv: {kid}: Schulart {schulart!r}, erlaubt {', '.join(STUFE_MUSTER)}")
            continue
        if not STUFE_MUSTER[schulart].match(z["Stufe"]):
            fehler.append(f"schedule.tsv: {kid} {schulart}: Stufe {z['Stufe']!r}")
        if not MODUL_MUSTER.match(z["Modul"]):
            fehler.append(f"schedule.tsv: {kid} {schulart}: Modul {z['Modul']!r}")
        if not WOCHE_MUSTER.match(z["Woche"]):
            fehler.append(f"schedule.tsv: {kid} {schulart}: Woche {z['Woche']!r}, erlaubt 12 oder 4-7")
    return fehler


def ungeplant(schedule, aktiv):
    """Aktive Karten ohne Zeile in schedule.tsv: kein Fehler, aber zu melden."""
    geplant = {kid for kid, _ in schedule}
    return sorted((k for k in aktiv if k not in geplant), key=schluessel)


def pruefe_uebersetzungen(deutsch):
    """Jede Karte einer Übersetzung braucht eine ID, die es in einer Quelle gibt."""
    fehler = []
    for pfad in uebersetzungen():
        rel = pfad.relative_to(WURZEL).as_posix()
        for _, _, kid, _, _ in karten(pfad.read_text(encoding="utf-8")):
            if not kid:
                fehler.append(f"{rel}: Karte ohne ID — Übersetzungen tragen die ID ihrer Vorlage")
            elif kid not in deutsch:
                fehler.append(f"{rel}: {kid} gibt es in keiner Quelle")
    return fehler


def main(argumente):
    pruefen = "--check" in argumente
    zuerst = [(WURZEL / a).resolve() if not pathlib.Path(a).is_absolute() else pathlib.Path(a)
              for a in argumente if a != "--check"]
    alle = list(quellen())
    reihenfolge = [p for p in zuerst if p in alle] + [p for p in alle if p not in zuerst]

    cards = lies_cards()
    schedule = lies_schedule()
    gesehen = {}
    fehler = []
    fehlend = 0
    for pfad in reihenfolge:
        rel = pfad.relative_to(WURZEL).as_posix()
        for _, _, kid, _, _ in karten(pfad.read_text(encoding="utf-8")):
            if not kid or NACHTRAG_MUSTER.match(kid):
                fehlend += 1
                basis = NACHTRAG_MUSTER.match(kid)
                if basis and basis.group(1) not in cards:
                    fehler.append(f"{rel}: Nachtrag zu {basis.group(1)}, die es nicht gibt")
            elif not ID_MUSTER.match(kid):
                fehler.append(f"{rel}: ungültige ID {kid!r}")
            elif kid in gesehen:
                fehler.append(f"{kid} doppelt: {gesehen[kid]} und {rel}")
            else:
                gesehen[kid] = rel
    fehler += pruefe_uebersetzungen(gesehen)
    if fehler:
        print("\n".join(fehler), file=sys.stderr)
        return 1
    if pruefen:
        fehler = [f"{kid} fehlt in cards.tsv" for kid in sorted(set(gesehen) - set(cards), key=schluessel)]
        fehler += [f"{kid} steht in cards.tsv als aktiv, aber in keiner Quelle"
                   for kid, z in cards.items() if z["Status"] == "aktiv" and kid not in gesehen]
        fehler += pruefe_tabellen(cards, schedule, gesehen)
        if fehlend:
            fehler.append(f"{fehlend} Karten ohne ID")
        if fehler:
            print("\n".join(fehler), file=sys.stderr)
            return 1
        offen = ungeplant(schedule, gesehen)
        if offen:
            print(f"Hinweis: {len(offen)} Karten ohne Zeile in schedule.tsv: "
                  f"{offen[0]} … {offen[-1]}", file=sys.stderr)
        print(f"{len(gesehen)} Karten, alle IDs eindeutig, Tabellen stimmig; "
              f"{len(uebersetzungen())} Übersetzungen passen dazu.")
        return 0

    vergeben = set(gesehen) | set(cards)

    def naechste(basis):
        if basis is None:
            n = max((schluessel(k)[0] for k in vergeben), default=0) + 1
            return f"K{n:04d}"
        tiefe = len(schluessel(basis))
        kinder = [schluessel(k)[tiefe] for k in vergeben
                  if k.startswith(basis + ".") and len(schluessel(k)) > tiefe]
        return f"{basis}.{max(kinder, default=0) + 1}"

    neu_vergeben = []
    aktuell = {}
    for pfad in reihenfolge:
        rel = pfad.relative_to(WURZEL).as_posix()
        text = pfad.read_text(encoding="utf-8")
        teile, pos, vorige = [], 0, None
        for start, ende, kid, frage, _ in karten(text):
            if not kid or NACHTRAG_MUSTER.match(kid):
                basis = NACHTRAG_MUSTER.match(kid).group(1) if kid else None
                vorbild = basis or vorige
                kid = naechste(basis)
                vergeben.add(kid)
                neu_vergeben.append((kid, vorbild, rel))
                for (vid, schulart), z in list(schedule.items()):
                    if vid == vorbild:
                        schedule[(kid, schulart)] = {**z, "ID": kid}
                alt = aktuell.get(vorbild) or cards.get(vorbild) or {}
            else:
                alt = cards.get(kid, {})
            teile += [text[pos:start], kid]
            pos = ende
            aktuell[kid] = {"ID": kid, "Fach": alt.get("Fach", ""),
                            "Leitidee": alt.get("Leitidee", ""), "Thema": alt.get("Thema", ""),
                            "Status": "aktiv", "Datei": rel, "Frage": " ".join(frage.split())}
            vorige = kid
        neu = "".join(teile) + text[pos:]
        if neu != text:
            pfad.write_text(neu, encoding="utf-8")

    for kid, zeile in cards.items():
        if kid not in aktuell:
            aktuell[kid] = {**zeile, "Status": "eingezogen"}
    schreib_tsv(CARDS, KOPF_CARDS, [aktuell[k] for k in sorted(aktuell, key=schluessel)])
    schreib_tsv(SCHEDULE, KOPF_SCHEDULE,
                [schedule[s] for s in sorted(schedule, key=lambda s: (schluessel(s[0]), s[1]))])
    for kid, vorbild, rel in neu_vergeben:
        if vorbild:
            print(f"neu: {kid} in {rel}, Attribute von {vorbild} übernommen — bitte prüfen")
        else:
            print(f"neu: {kid} in {rel}, ohne Vorbild — Attribute in cards.tsv und schedule.tsv eintragen")
    aktiv = sum(z["Status"] == "aktiv" for z in aktuell.values())
    print(f"{aktiv} aktive Karten, nächste freie ID: {naechste(None)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
