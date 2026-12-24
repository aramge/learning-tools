# Learning box A7 (Leitner box)

A Leitner box for A7 flashcards (105 × 74 mm, standing landscape) with five compartments,
for a series of 120. Made of brown corrugated cardboard, glued with white glue (PVA wood glue)
and angles of copy paper (80 g/m², A4). The angles carry only tension and shear, so normal paper
is enough.

Everything here exists in two versions: **English with Kiswahili** below each paragraph (for
Tanzania, files without a language suffix) and **German** (suffix `.de`). The Kiswahili is
unchecked; someone local needs to read it before the series.

| What | English with Kiswahili | German |
|---|---|---|
| Assembly instructions with cutting list | [`build/montage.pdf`](build/montage.pdf) | [`build/montage.de.pdf`](build/montage.de.pdf) |
| How to learn with the box | [`build/lernkasten_anleitung.pdf`](build/lernkasten_anleitung.pdf) | [`build/lernkasten_anleitung.de.pdf`](build/lernkasten_anleitung.de.pdf) |
| 8 flashcards on the Leitner system | [`karten/build/leitner.pdf`](karten/build/leitner.pdf) | [`karten/build/leitner.de.pdf`](karten/build/leitner.de.pdf) |
| Blank cards | [`karten/build/blanko.pdf`](karten/build/blanko.pdf) | |

Published: the English/Kiswahili version on ngarumavtc.org/math/, the German one on
ramge-pm.de/mathe/ (links in `www/extra.html` of NgarumaVTC/math and aramge/mathe).

## Design

1. **Five inner boxes without a bottom**, open at the top, all the same width and height, of
   different depth. Each box has 2 end walls across the full width and 2 long walls standing
   between the end walls, so the dividers reach the outer long walls. The 4 upright corners are
   glued on the **outside** with paper angles.
2. The inner boxes are **glued together** in a row. Two end walls side by side form a divider.
3. The **outer box** has no angles. It is glued onto the block with white glue in lines, not over
   the whole surface, so the cardboard does not get wet: first the bottom under the block, then
   the end walls at the ends, finally the long walls over everything. Weigh it down while it dries.

So the neighbouring boxes and the outer box hide most of the paper angles. In all walls the
flutes run **upright**, so from above you look into the flutes. In the outer bottom they run
lengthwise.

## Dimensions (t = 4 mm)

| | |
|---|---|
| Outside | 398 × 125 × 50 mm |
| Inside width / height | 109 mm (card 105) / 46 mm, the card sticks out 28 mm |
| Compartments, inside length | 25 / 40 / 60 / 90 / 135 mm (≈ 100 / 160 / 240 / 360 / 540 cards) |
| Dividers | 2 t = 8 mm |

## Parts per box (t = 4 mm; across × along the flutes)

| | Part | Pcs | Size |
|---|---|---|---|
| A | Outer long wall | 2 | 398 × 50 |
| E | Outer end wall | 2 | 117 × 50 |
| U | Outer bottom | 1 | 117 × 390 |
| S | Inner end wall | 10 | 117 × 46 |
| L1–L5 | Long wall, box n | 2 each | 25 / 40 / 60 / 90 / 135 × 46 |
| K | Paper angle, strip 30 mm, folded in the middle | 20 | 46 long, 4 per inner box |

## Building the files

```sh
freecadcmd lernkasten.py                  # about 10 s: drawings, cutting list, assembly instructions
LERNKASTEN_T=3 freecadcmd lernkasten.py   # other cardboard thickness
./build_anleitung.sh                      # the guides (Emacs org export)
make -C karten                            # flashcards (lualatex, tex/ of this repository)
```

The parameters are at the top of `lernkasten.py`, among them `T`, `H`, `FACH`, `ANGLE_LEG`,
`BOARD` and `N_BOXES`. The script checks that no parts overlap, that every part touches another
one and that the hollow space is exactly the compartments. It also checks that all DXF contours
are closed and that the nest keeps its gaps and margins.

| File in `build/` | Content |
|---|---|
| `montage.pdf`, `montage.de.pdf` | assembly instructions with parts list and tools |
| `lernkasten.FCStd` / `.step` | assembly, parameter table |
| `dxf/<part>.dxf` | single parts (layer `AUSSEN` = cut, `INFO` = flute arrow) |
| `zuschnitt.pdf` | parts list, strip plan for one box with cutting table (fewer steps rather than less area), paper angles, material for the series (German, workshop sheet) |
| `zuschnitt.dxf` | the parts of one box nested to save area |
| `bogen.pdf` / `.dxf` | nest on one cardboard sheet (`BOARD`, flutes parallel to its second side) |

In the nest the parts are not turned, so the flute direction stays right. On 1200 × 800 four
boxes fit on a sheet. For 120 boxes plus 5 % scrap that is **32 sheets**, plus about 0.6 sheets
of A4 copy paper per box (72 sheets for the series).

## Before the series

1. **Measure the cardboard** (4 mm assumed); if it differs, change `T` and rebuild. All sizes
   follow.
2. Build a **trial box**. If the card does not slide in easily across its width, raise `PLAY_W`.
3. Set `BOARD` to the sheet size you actually get.

## Guide for students

[`lernkasten_anleitung.org`](lernkasten_anleitung.org): how to learn with the box (Leitner
system, study plan, blank cards in class, finding answers), in simple English with Kiswahili,
examples for Tanzania (Kilimanjaro, daladala, mtihani). German:
[`lernkasten_anleitung.de.org`](lernkasten_anleitung.de.org), plain language from year 5.

## Flashcards

[`karten/`](karten/README.md): 8 cards on the Leitner system, in the cut-out layout shared with
the content repositories (`tex/karteikarten.tex`), and a sheet of blank cards.
