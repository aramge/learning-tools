# Blank cards and tab cards

| File | Content |
|---|---|
| [`build/blanko.pdf`](build/blanko.pdf) | 1 sheet of blank A7 cards (cut lines only), from `blanko.tex` |
| [`build/reiter.pdf`](build/reiter.pdf) | 5 tab cards 1–5, from `reiter.py` |
| [`build/schedule.pdf`](build/schedule.pdf) | 1 schedule card (German): on which day *d* of the month compartments 2–5 are due; 105 × 87 mm, so the text sticks out above the other cards; from `schedule.tex` |

All cards share one layout, `tex/karteikarten.tex`: the blank cards are the same card without
content. Cards with text are made in the content repositories, with `flashcards/cut_out.py`
(maths fact sheets) or `flashcards/from_table.py` (a TSV or Anki text file). The 8 cards on
the Leitner system are in the maths repositories, section "Learning box" of
`basics/learning/flashcards-learning.tex`. Until 25.12.2026 blank cards came from a
`karten.py` with frames 7 mm from the edge; that is gone.

## Building

    make

Needs lualatex with Latin Modern (blank cards) and pdflatex with `lmodern`, `tikz`, `babel`
(tab cards).

## Printing and cutting

- A4, **actual size** (100 %), not "fit to page".
- Blank cards, tab cards and the schedule card: **one side.** Cards with text: both sides, flip on the long
  edge; print one sheet first and hold it against the light.
- Paper: 160–200 g/m² goes through most printers and is stiff enough for the box.
