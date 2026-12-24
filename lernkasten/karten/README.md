# Blank cards and tab cards

| File | Content |
|---|---|
| [`build/blanko.pdf`](build/blanko.pdf) | 1 sheet of blank A7 cards (frame, cut lines), from `karten.py --blanko 1` |
| [`build/reiter.pdf`](build/reiter.pdf) | 5 tab cards 1–5, from `reiter.py` |

Cards with text are made in the content repositories (`tex/karteikarten.tex`). The 8 cards on
the Leitner system are there too, section "Learning box" of
`basics/learning/flashcards-learning.tex`. Until 24.12.2026 they were here, and `karten.py`
also read Anki text files; that is gone.

## Building

    make

Needs pdflatex with `lmodern`, `tikz`, `babel`.

## Printing and cutting

- A4, **actual size** (100 %), not "fit to page".
- Blank cards: **both sides, flip on the long edge.** Print one sheet first and hold it
  against the light. Tab cards: one side.
- Paper: 160–200 g/m² goes through most printers and is stiff enough for the box.
