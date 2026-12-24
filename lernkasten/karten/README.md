# Flashcards for the learning box

| File | Content |
|---|---|
| [`leitner.tex`](leitner.tex) → [`build/leitner.pdf`](build/leitner.pdf) | 8 cards on the Leitner system: question in English, answer in English with Kiswahili below and a sentence to say aloud (*Sema*); Kiswahili unchecked |
| [`leitner.de.tex`](leitner.de.tex) → [`build/leitner.de.pdf`](build/leitner.de.pdf) | the same 8 cards in German |
| [`build/blanko.pdf`](build/blanko.pdf) | 1 sheet of blank cards (frame, cut lines), from `karten.py --blanko 1` |
| [`build/reiter.pdf`](build/reiter.pdf) | 5 tab cards 1–5, from `reiter.py` |

The Leitner cards use the cut-out layout of the content repositories, `tex/karteikarten.tex`:
A7 landscape, 8 cards per A4 sheet, both sides, the answers mirrored for duplex printing along
the long edge. They are not in a `cards.tsv`, so the header shows `Leitner n` instead of ID,
level and subject (`\kartenkopf`). Content after the guide `../lernkasten_anleitung.org`; on
24.12.2026 cut from 16 to 8 cards, one sheet. No "can/should" in the sense of permission or
advice: order, prohibition or "at most". Compartment is *chumba* in Kiswahili.

`karten.py` still turns an Anki text file (Basic: front, back, tags; tab-separated) into cards
of its own simpler layout, for cards of your own: `./karten.py file.txt` → `build/file.pdf`.

## Building

    make

Needs lualatex with Latin Modern (Leitner cards) and pdflatex with `lmodern`, `tikz`, `babel`
(blank and tab cards).

## Printing and cutting

- A4, **actual size** (100 %), not "fit to page".
- **Both sides, flip on the long edge.** Print one sheet first and hold it against the light.
- Paper: 160–200 g/m² goes through most printers and is stiff enough for the box.
