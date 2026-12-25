#!/usr/bin/env python3
"""Five tab cards 1–5 for a portable card box, on one A4 sheet, one side.

Body A7 landscape (105 × 74 mm), with a 10 mm tab on top. The five tabs share the long side
without gaps (21 mm each); their flanks are slanted and rounded. Total height 84 mm, the box
holds 88 mm.

On the sheet three cards lie landscape on the left, two turned by 90° on the right. Each has
its full outline and a gap to its neighbour and to the paper edge.

    ./reiter.py                    # -> build/reiter.pdf

Printing: A4, actual size (100 %), one side.
"""

import math
import os
import shutil
import subprocess
import sys
import tempfile

import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CARD_W, CARD_H = 105.0, 74.0     # A7 landscape, as tex/karteikarten.tex
PAGE_W, PAGE_H = 210.0, 297.0

PREAMBLE = r"""\documentclass{article}
\usepackage[paperwidth=210mm,paperheight=297mm,margin=0mm]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[%(babel)s]{babel}
\usepackage{lmodern}
\usepackage{tikz}
\pagestyle{empty}
\setlength{\parindent}{0pt}
"""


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

TAB_H = 10.0                     # tab height
TAB_N = 5
TAB_W = CARD_W / TAB_N           # 21 mm
FULL_H = CARD_H + TAB_H          # 84 mm
TAB_SLANT = 2.5                  # flank: offset at the top against the foot of the tab
TAB_R = 2.0                      # radius of the rounded corners of the tab
GAP = 4.0                        # gap between the cards
MARGIN = (PAGE_W - CARD_W - GAP - FULL_H) / 2   # margin left and right, 8.5 mm
DIGIT_PT = 28
FOOT_Y = 8.0
CUT = r"\draw[black!55, line width=0.25pt]"


def outline(i):
    """Outline of card i in card coordinates: [(x, y, rounded)], counter-clockwise."""
    a, b = i * TAB_W, (i + 1) * TAB_W
    top = CARD_H
    pts = [(0, 0, False), (CARD_W, 0, False)]
    if i < TAB_N - 1:
        pts.append((CARD_W, top, False))
    pts += [(b, top, True), (b - TAB_SLANT, top + TAB_H, True),
            (a + TAB_SLANT, top + TAB_H, True), (a, top, True)]
    if i > 0:
        pts.append((0, top, False))
    return pts


def path_tex(pts, place):
    """TikZ path; rounded corners as circular arcs (cubic Bézier curves)."""
    def P(x, y):
        return "(%.3fmm,%.3fmm)" % place(x, y)

    s = P(pts[0][0], pts[0][1])
    for k in range(1, len(pts)):
        x0, y0, _ = pts[k - 1]
        x1, y1, rounded = pts[k]
        x2, y2, _ = pts[(k + 1) % len(pts)]
        if not rounded:
            s += " -- " + P(x1, y1)
            continue
        l0, l2 = math.hypot(x0 - x1, y0 - y1), math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x0 - x1) / l0, (y0 - y1) / l0
        vx, vy = (x2 - x1) / l2, (y2 - y1) / l2
        alpha = math.acos(ux * vx + uy * vy)
        d = TAB_R / math.tan(alpha / 2)
        h = 4 / 3 * math.tan((math.pi - alpha) / 4) * TAB_R
        s += " -- %s .. controls %s and %s .. %s" % (
            P(x1 + ux * d, y1 + uy * d), P(x1 + ux * (d - h), y1 + uy * (d - h)),
            P(x1 + vx * (d - h), y1 + vy * (d - h)), P(x1 + vx * d, y1 + vy * d))
    return s + " -- cycle"


def placement(i):
    """Map card coordinates -> sheet, and the rotation of the digit."""
    if i < 3:                                 # left, landscape, tab on top
        y0 = (PAGE_H - 3 * FULL_H - 2 * GAP) / 2 + (2 - i) * (FULL_H + GAP)
        return (lambda x, y: (MARGIN + x, y0 + y)), 0
    x0 = MARGIN + CARD_W + GAP                # right, turned by 90°, tab to the right
    y0 = (PAGE_H - 2 * CARD_W - GAP) / 2 + (4 - i) * (CARD_W + GAP)
    return (lambda x, y: (x0 + y, y0 + CARD_W - x)), -90


def card_tex(i):
    """Card i (0..4): outline as cut line, digit in the tab."""
    place, angle = placement(i)
    cx, cy = place((i + 0.5) * TAB_W, CARD_H + TAB_H / 2)
    return [CUT + " %s;" % path_tex(outline(i), place),
            r"\node[inner sep=0pt, rotate=%d, font=\fontsize{%d}{%d}\selectfont] at (%.3fmm,%.3fmm) {%d};"
            % (angle, DIGIT_PT, DIGIT_PT, cx, cy, i + 1)]


def main():
    src = os.path.abspath(__file__)
    h, d = git_info(src)
    s = [r"\begin{tikzpicture}[remember picture, overlay, shift={(current page.south west)}]"]
    for i in range(TAB_N):
        s += card_tex(i)
    style = r"inner sep=0pt, text=black!45, font=\ttfamily\fontsize{5}{6}\selectfont"
    s.append(r"\node[anchor=base west, %s] at (%.2fmm,%.2fmm) {karten/reiter.py};"
             % (style, MARGIN, FOOT_Y))
    s.append(r"\node[anchor=base, %s] at (%.2fmm,%.2fmm) {%s, %s};"
             % (style, PAGE_W / 2, FOOT_Y, tex_escape(h), d))
    s.append(r"\end{tikzpicture}\null")
    # Only digits on the cards; the language just fills the babel placeholder of PREAMBLE.
    tex = PREAMBLE.replace("%(babel)s", "british") + "\\begin{document}\n%s\n\\end{document}\n" % "\n".join(s)

    out = os.path.join(HERE, "build", "reiter.pdf")
    tmp = tempfile.mkdtemp(prefix="reiter-")
    try:
        with open(os.path.join(tmp, "r.tex"), "w", encoding="utf-8") as f:
            f.write(tex)
        for _ in range(2):  # remember picture needs two runs
            r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "r.tex"],
                               cwd=tmp, capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stdout[-3000:])
        shutil.copy(os.path.join(tmp, "r.pdf"), out)
    finally:
        shutil.rmtree(tmp)
    print("%s: %d tabs, %.0f × %.0f mm" % (os.path.relpath(out), TAB_N, CARD_W, FULL_H),
          file=sys.stderr)


if __name__ == "__main__":
    main()
