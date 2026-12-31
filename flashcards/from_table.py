#!/usr/bin/env python3
"""Flashcards to cut out from a table, with the common layout tex/karteikarten.tex.

  python3 from_table.py CARDS.txt [-o OUT.pdf] [--subject tmux] [--prefix T]
  python3 from_table.py CARDS.tsv [-o OUT.pdf] [--kind vokabel] [--prefix S] [--start 1]

Input, recognised by its content:

- Anki text export (lines "#separator:tab", "#columns:…"): columns front, back, tags.
  HTML <b>, <i>, <br> becomes TeX. The last part of the first tag ("tmux::Panes" →
  "Panes") is the topic in the footer; the subject in the header comes from --subject,
  otherwise from the last part of "#deck:" ("Lernkasten::tmux" → "tmux").
- TSV with a header row. Columns (front and back required): id, level, subject, topic,
  front, back, new, note, kind (frage or vokabel, overrides
  --kind, for mixed sheets). Plain text; " | " is a line break.

Cards without id get PREFIX plus a four-digit number from --start on. --kind frage
(default) puts the answer top left; --kind vokabel is for languages (both sides centred,
back in italics, "new" small below). Content repositories can also import this file and
call build() with cards they made themselves.

Needs lualatex with Latin Modern. Prints a warning for every card that is too high.
"""

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(os.path.dirname(HERE), "tex")

FIELDS = ("id", "level", "subject", "topic", "front", "back", "new", "note", "kind")


def escape(s):
    """Plain text → TeX."""
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
           "^": r"\textasciicircum{}", "<": r"\textless{}", ">": r"\textgreater{}",
           "→": r"\,$\rightarrow$\,"}
    return "".join(rep.get(c, c) for c in s)


def plain(s):
    """Plain table text → TeX; " | " is a line break."""
    return r"\newline ".join(escape(part) for part in s.split(" | "))


def from_html(s):
    """Anki field with <b>, <i>, <br> → TeX. Other tags are dropped."""
    out = []
    for part in re.split(r"(<[^>]+>)", s):
        if not part.startswith("<"):
            out.append(escape(html.unescape(part)))
            continue
        tag = part.strip("<>/ ").split()[0].lower() if part.strip("<>/ ") else ""
        closing = part.startswith("</")
        if tag == "br":
            out.append(r"\newline ")
        elif tag in ("b", "strong"):
            out.append("}" if closing else r"\textbf{")
        elif tag in ("i", "em"):
            out.append("}" if closing else r"\textit{")
    return "".join(out)


def read_anki(lines, subject):
    meta, rows = {}, []
    for line in lines:
        if line.startswith("#"):
            k, _, v = line[1:].partition(":")
            meta[k.strip()] = v.strip()
            continue
        if line.strip():
            rows.append(line.split("\t"))
    if not subject and "deck" in meta:
        subject = meta["deck"].split("::")[-1]
    cards = []
    for r in rows:
        tags = (r[2] if len(r) > 2 else "").split()
        topic = tags[0].split("::")[-1] if tags else ""
        cards.append({"subject": escape(subject or ""), "topic": escape(topic),
                      "front": from_html(r[0]), "back": from_html(r[1])})
    return cards


def read_tsv(lines):
    rows = [line.split("\t") for line in lines if line.strip() and not line.startswith("#")]
    head = [h.strip().lower() for h in rows[0]]
    missing = {"front", "back"} - set(head)
    if missing:
        sys.exit("from_table: columns missing: %s" % ", ".join(sorted(missing)))
    cards = []
    for r in rows[1:]:
        d = dict(zip(head, r + [""] * len(head)))
        cards.append({k: (d.get(k, "") if k == "id" else plain(d.get(k, ""))) for k in FIELDS})
    return cards


def number(cards, prefix, start):
    for i, c in enumerate(cards):
        if not c.get("id"):
            c["id"] = "%s%04d" % (prefix, start + i)


def card_tex(c, kind):
    opts = []
    kind = c.get("kind") or kind
    if kind != "frage":
        opts.append("art=" + kind)
    for key, tex_key in (("level", "stufe"), ("subject", "fach"), ("new", "neu")):
        if c.get(key):
            opts.append("%s={%s}" % (tex_key, c[key]))
    back = c["back"] + (r"\zusatz{%s}" % c["note"] if c.get("note") else "")
    return "\\karte[%s]{%s}{%s}{%s}\n" % (", ".join(opts), escape(c["id"]), c["front"], back)


def build(cards, out_pdf, kind="frage", lang="de"):
    """cards: dicts with TeX in level, subject, topic, front, back, new, note; id plain."""
    body, topic = [], None
    for c in cards:
        if c.get("topic", "") != topic:
            topic = c.get("topic", "")
            body.append("\\herkunft{%s}\n" % topic)
        body.append(card_tex(c, kind))
    doc = ("\\documentclass[11pt]{article}\n\\def\\blattsprachename{%s}\n\\input{praeambel}\n"
           "\\def\\karteneigenedaten{}\n\\input{karteikarten}\n\\begin{document}\n%s"
           "\\end{document}\n" % (lang, "".join(body)))
    env = dict(os.environ, TEXINPUTS=TEX_DIR + ":" + os.environ.get("TEXINPUTS", ""))
    tmp = tempfile.mkdtemp(prefix="from-table-")
    try:
        with open(os.path.join(tmp, "k.tex"), "w", encoding="utf-8") as f:
            f.write(doc)
        for _ in range(2):  # remember picture needs two runs
            r = subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error", "k.tex"],
                               cwd=tmp, env=env, capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stdout[-3000:])
        log = open(os.path.join(tmp, "k.log"), encoding="utf-8", errors="replace").read()
        for w in re.findall(r"Karte [^\n]*zu hoch[^\n]*", log):
            print("  WARNING: " + w, file=sys.stderr)
        os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
        shutil.copy(os.path.join(tmp, "k.pdf"), out_pdf)
    finally:
        shutil.rmtree(tmp)
    sheets = -(-len(cards) // 8)
    print("%s: %d cards, %d sheets" % (out_pdf, len(cards), sheets), file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("input")
    ap.add_argument("-o", "--out", help="PDF (default: build/<name>.pdf next to the input)")
    ap.add_argument("--kind", choices=("frage", "vokabel"), default="frage")
    ap.add_argument("--subject", default="", help="subject in the header")
    ap.add_argument("--prefix", default="", help="ID prefix for cards without id")
    ap.add_argument("--start", type=int, default=1, help="first card number")
    ap.add_argument("--lang", default="de", choices=("de", "en", "sw"),
                    help="language of the fixed layout texts")
    a = ap.parse_args()
    lines = open(a.input, encoding="utf-8").read().splitlines()
    if any(line.startswith("#separator") or line.startswith("#columns") for line in lines[:10]):
        cards = read_anki(lines, a.subject)
    else:
        cards = read_tsv(lines)
        if a.subject:
            for c in cards:
                c["subject"] = c.get("subject") or escape(a.subject)
    number(cards, a.prefix, a.start)
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.input)), "build",
                                os.path.splitext(os.path.basename(a.input))[0] + ".pdf")
    build(cards, out, a.kind, a.lang)


if __name__ == "__main__":
    main()
