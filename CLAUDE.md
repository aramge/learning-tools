# Hinweise für Claude

Überblick in [README.md](README.md). Öffentliches Repo, MIT.

- Entstanden am 23.12.2026 aus `NgarumaVTC/math` (`lib/` → `tex/`, `scripts/`, Teile von
  `flashcards/` und `aids/`) und `NgarumaVTC/lernkasten` (→ `lernkasten/`), jeweils mit
  Historie. Plan im (privaten) Dach-Repo, `plans/mathe-umzug.org`.
- Hier liegt **kein Unterrichtsinhalt**, nur Werkzeug und wortlose Hilfsmittel. Inhalt gehört
  nach `aramge/mathe` (deutsch) oder `NgarumaVTC/math` (englisch mit Swahili).
- Beide Seiten bauen damit. Eine Änderung an `tex/` oder `scripts/` erst in **beiden**
  Repos bauen (`make test`), dann committen.
- Skripte arbeiten auf dem Repo, aus dem sie aufgerufen werden (`git rev-parse
  --show-toplevel`), nie auf diesem hier.
- Keine Namen, keine Schule, keine Orte, keine lokalen Pfade. `scripts/check_private.py`
  prüft gegen beide privaten Repos (`.check-private`); Hooks: `git config core.hooksPath .githooks`.
- Voreinstellungen je Repo in dessen `learning-tools.conf` (`sprache=…`, `schulart=…`):
  Sprache der Dateien ohne Endung (`tex/blattsprache.lua`) und Schulart der Lernkarten
  (`kartendaten.lua`, `cut_out.py`, `ids.py`). Ohne Datei: `de` und `gymnasium` (mathe).
  NgarumaVTC/math hat `sw` und `vtc`. Hat die Begriffsliste keine Spalte `de`, setzt
  `begriffe.tex` sie dreispaltig.
- **Ein Layout für alle Lernkarten:** `tex/karteikarten.tex`, Kartenarten `frage` und
  `vokabel`; aus Tabellen über `flashcards/from_table.py`. Keine zweiten Setzer. Änderungen
  wirken auch auf Kartensätze außerhalb der beiden Mathe-Repos (Vokabeln, Referenzkarten).
  Gedruckt wird in der Regel doppelseitig (lange Kante) auf `kal-drucker`, der
  maßkalibrierten Queue; leere Karten einseitig.
- Schrift ausschließlich Latin Modern.
- Code, Kommentare in Skripten, Schalter und Dateinamen englisch; ältere deutsche Kommentare
  bleiben, bis man die Datei anfasst.
