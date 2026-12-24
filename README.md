# learning-tools

Tools shared by two independent sets of teaching material: German maths tutoring
(`aramge/mathe`) and the maths course of Ngaruma Vocational Training Centre, Tanzania
(`NgarumaVTC/math`). This repository holds no lesson content of its own.

| Folder | What it is |
|---|---|
| `tex/` | LaTeX and Lua: preamble (Latin Modern), worksheet layouts, glossary terms (`\begriff`), flashcards |
| `flashcards/` | `ids.py` checks a repository's `flashcards/cards.tsv`; `cut_out.py` builds cut-out sheets |
| `scripts/` | `check_private.py` (blocks names and local paths, used by every public repo's hooks), `publish.sh` (release list → web page) |
| `lernkasten/` | Leitner box from corrugated cardboard: assembly instructions, guide and Leitner cards, each in English with Kiswahili and in German |
| `dice-deck/`, `letter-tiles/`, `memory/` | Teaching aids without words |

## Use

Check out next to the content repository and put `tex/` on `TEXINPUTS`; the content
repository's `Makefile` does that (`TOOLS ?= ../learning-tools`). Glossary and flashcard data
are read from the repository being built (`basics/glossary/`, `flashcards/`), not from here.

The scripts work on the repository they are called from (its git top level). Each public
repository names its blocklists in a file `.check-private`; see `scripts/check_private.py`.

## Licence

MIT, see [LICENSE](LICENSE). The lesson material in the content repositories is CC BY-SA 4.0.
