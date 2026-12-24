#!/usr/bin/env python3
"""Blank flashcards A7 on A4 to cut out: frames and cut lines, both sides.

8 cards per A4 sheet (2 columns × 4 rows of 105 × 74 mm, no margin). Odd pages carry the
cut lines, even pages are mirrored left/right for duplex printing along the long edge. Each
card has its own frame 7 mm from its edge, so the frame stays whole despite the printer
margin and a slanted cut.

    ./karten.py --blanko 1         # build/blanko.pdf, 1 sheet of blank cards

Cards with text are made in the content repositories (tex/karteikarten.tex); the Leitner
cards are part of basics/learning there. Until 24.12.2026 this script also read Anki text
files; that is gone.

Printing: A4, actual size (100 %, not "fit to page"), both sides, long edge.
"""

import argparse
import datetime
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

CARD_W, CARD_H = 105.0, 74.0     # A7 landscape, mm
COLS, ROWS = 2, 4                # 2 × 105 = 210, 4 × 74 = 296 (A4: 210 × 297)
PAGE_W, PAGE_H = 210.0, 297.0
FRAME = 7.0                      # frame distance from the card edge
PAD = 4.0                        # text distance from the frame
LABEL = 6.0                      # header line in the card (tag, number)
FOOT_Y = 5.0                     # footer of the sheet, distance from the paper edge
SIZES = "20,18,16,14,13,12,11,10,9,8"  # font sizes in pt, largest first

PREAMBLE = r"""\documentclass{article}
\usepackage[paperwidth=210mm,paperheight=297mm,margin=0mm]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[%(babel)s]{babel}
\usepackage{lmodern}
\usepackage{tikz}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\newsavebox\cardbox
\newlength\cardtextw
\newlength\cardtexth
\newif\iffitdone
\makeatletter
%% #1 width, #2 height, #3 text: the largest size from \fitsizes that fits
\newcommand\fittext[3]{%
  \setlength\cardtextw{#1}\setlength\cardtexth{#2}\fitdonefalse
  \@for\fit@s:=\fitsizes\do{%
    \iffitdone\else
      \sbox\cardbox{\parbox{\cardtextw}{\centering
        \fontsize{\fit@s}{\fpeval{1.25*\fit@s}}\selectfont #3\par}}%
      \ifdim\dimexpr\ht\cardbox+\dp\cardbox\relax>\cardtexth\else\fitdonetrue\fi
    \fi}%
  \iffitdone\else\PackageWarning{karten}{Text passt nicht auf die Karte}\fi
  \usebox\cardbox}
\makeatother
"""


def log(msg):
    print(msg, file=sys.stderr)


def tex_escape(s):
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
           "^": r"\textasciicircum{}"}
    return "".join(rep.get(c, c) for c in s)






def git_info(path):
    """Short hash and date of the file's last commit, '+' for uncommitted changes."""
    rel = os.path.relpath(path, HERE)

    def git(*a):
        return subprocess.run(("git",) + a, cwd=HERE, capture_output=True,
                              text=True).stdout.strip()
    h = git("log", "-1", "--format=%h", "--", rel)
    d = git("log", "-1", "--format=%cd", "--date=format:%d.%m.%Y", "--", rel)
    dirty = subprocess.run(("git", "diff", "--quiet", "HEAD", "--", rel), cwd=HERE).returncode
    if not h:
        return "no git", datetime.date.today().strftime("%d.%m.%Y")
    if dirty:
        return h + "+", datetime.date.today().strftime("%d.%m.%Y")
    return h, d


def card_origin(i, back):
    """Lower left corner of card i (0..7) on the sheet, in mm."""
    col, row = i % COLS, i // COLS
    if back:
        col = COLS - 1 - col
    return col * CARD_W, PAGE_H - (row + 1) * CARD_H


def card_tex(x, y, text, left, right):
    tw = CARD_W - 2 * (FRAME + PAD)
    th = CARD_H - 2 * (FRAME + PAD) - LABEL
    cx = x + CARD_W / 2
    cy = y + FRAME + PAD + th / 2
    s = [r"\draw[line width=0.6pt, rounded corners=2mm] (%.2fmm,%.2fmm) rectangle (%.2fmm,%.2fmm);"
         % (x + FRAME, y + FRAME, x + CARD_W - FRAME, y + CARD_H - FRAME)]
    ly = y + CARD_H - FRAME - PAD / 2
    if left:
        s.append(r"\node[anchor=north west, inner sep=0pt, text=black!55, font=\fontsize{7}{8}\selectfont]"
                 r" at (%.2fmm,%.2fmm) {%s};" % (x + FRAME + PAD / 2, ly, left))
    if right:
        s.append(r"\node[anchor=north east, inner sep=0pt, text=black!55, font=\fontsize{7}{8}\selectfont]"
                 r" at (%.2fmm,%.2fmm) {%s};" % (x + CARD_W - FRAME - PAD / 2, ly, right))
    if text:
        s.append(r"\node[inner sep=0pt] at (%.2fmm,%.2fmm) {\fittext{%.2fmm}{%.2fmm}{%s}};"
                 % (cx, cy, tw, th, text))
    return s


def page_tex(cards, back, cutlines, foot):
    s = [r"\begin{tikzpicture}[remember picture, overlay, shift={(current page.south west)}]"]
    if cutlines:
        for c in range(COLS + 1):
            s.append(r"\draw[black!40, line width=0.2pt] (%.2fmm,0) -- (%.2fmm,%.2fmm);"
                     % (c * CARD_W, c * CARD_W, PAGE_H))
        for r in range(ROWS + 1):
            yy = PAGE_H - r * CARD_H
            s.append(r"\draw[black!40, line width=0.2pt] (0,%.2fmm) -- (%.2fmm,%.2fmm);"
                     % (yy, PAGE_W, yy))
    for i, (text, left, right) in enumerate(cards):
        x, y = card_origin(i, back)
        s += card_tex(x, y, text, left, right)
    fl, fc, fr = foot
    style = r"inner sep=0pt, text=black!45, font=\ttfamily\fontsize{5}{6}\selectfont"
    s.append(r"\node[anchor=base west, %s] at (%.2fmm,%.2fmm) {%s};"
             % (style, FRAME + PAD / 2, FOOT_Y, fl))
    s.append(r"\node[anchor=base, %s] at (%.2fmm,%.2fmm) {%s};" % (style, PAGE_W / 2, FOOT_Y, fc))
    s.append(r"\node[anchor=base east, %s] at (%.2fmm,%.2fmm) {%s};"
             % (style.replace(r"\ttfamily", ""), PAGE_W - FRAME - PAD / 2, FOOT_Y, fr))
    s.append(r"\end{tikzpicture}")
    s.append(r"\null\newpage")
    return "\n".join(s)


def build(sheets, src, out_pdf):
    """sheets: list of (fronts, backs), up to 8 each (text, left, right)."""
    h, d = git_info(src)
    name = tex_escape(os.path.relpath(src, os.path.dirname(HERE)))
    n_pages = 2 * len(sheets)
    body = []
    for k, (front, back) in enumerate(sheets):
        for side, cards in ((0, front), (1, back)):
            p = 2 * k + side + 1
            foot = (name, "%s, %s" % (tex_escape(h), d),
                    "%d/%d" % (p, n_pages))
            body.append(page_tex(cards, side == 1, side == 0, foot))
    tex = (PREAMBLE.replace("%(babel)s", "british")
           + "\\newcommand\\fitsizes{%s}\n\\begin{document}\n%s\n\\end{document}\n"
           % (SIZES, "\n".join(body)))

    tmp = tempfile.mkdtemp(prefix="karten-")
    try:
        with open(os.path.join(tmp, "k.tex"), "w", encoding="utf-8") as f:
            f.write(tex)
        for _ in range(2):  # remember picture needs two runs
            r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "k.tex"],
                               cwd=tmp, capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stdout[-3000:])
        warn = re.findall(r"Package karten Warning: .*", open(os.path.join(tmp, "k.log")).read())
        if warn:
            log("  WARNING: %d card(s) with too much text (the smallest size is not enough)" % len(warn))
        os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
        shutil.copy(os.path.join(tmp, "k.pdf"), out_pdf)
    finally:
        shutil.rmtree(tmp)
    log("%s: %d sheets, %d pages (%s, %s)" % (os.path.relpath(out_pdf), len(sheets), n_pages, h, d))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--blanko", type=int, default=0, metavar="N",
                    help="N sheets of blank cards to build/blanko.pdf")
    a = ap.parse_args()
    if not a.blanko:
        ap.error("give --blanko N")
    if a.blanko:
        empty = [("", "", "")] * COLS * ROWS
        build([(empty, empty)] * a.blanko, os.path.abspath(__file__),
              os.path.join(HERE, "build", "blanko.pdf"))




if __name__ == "__main__":
    main()
