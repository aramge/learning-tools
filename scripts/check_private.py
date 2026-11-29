#!/usr/bin/env python3
"""Refuse anything private in this public repository.

  scripts/check_private.py            check every file in the working tree
  scripts/check_private.py --staged   check only files staged for commit (pre-commit hook)
  scripts/check_private.py FILE …     check these files

The blocked words are not stored here. They come from the private tutoring repository:
every top-level folder name there except common/, www/ and build/ (one folder per
student), plus every line of its www/sperrwoerter.txt. Point MATH_PRIVATE_REPO at that
repository; the default is ../mathe-nachhilfe next to NgarumaVTC/, i.e.
~/sync/gh/mathe-nachhilfe. Without it the check fails rather than passing silently.

Also refused: links into the private repository's student folders, local paths
(/home/…, sync/gh), and PDFs whose text or metadata contain a blocked word. PDFs are
read with pdftotext/pdfinfo from poppler-utils if they are on the PATH, otherwise via
`nix shell nixpkgs#poppler-utils`.

A line containing the marker `check_private: allow` is skipped, for code that itself
searches for local paths.
"""
import os, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PRIVATE = pathlib.Path(os.environ.get(
    "MATH_PRIVATE_REPO", ROOT.parent.parent / "mathe-nachhilfe")).expanduser()
SKIP_DIRS = {".git", "build"}
TEXT_SUFFIXES = {".tex", ".org", ".md", ".py", ".sh", ".lua", ".html", ".tsv", ".list",
                 ".txt", ".bib", ".gitignore", ""}


def blocked_words():
    if not (PRIVATE / "www" / "sperrwoerter.txt").is_file():
        sys.exit(f"check_private: blocklist not found in {PRIVATE} "
                 "(set MATH_PRIVATE_REPO)")
    words = {d.name for d in PRIVATE.iterdir()
             if d.is_dir() and not d.name.startswith(".")
             and d.name not in {"common", "www", "build"}}
    for line in (PRIVATE / "www" / "sperrwoerter.txt").read_text().splitlines():
        w = line.split("#", 1)[0].strip()
        if w:
            words.add(w)
    return sorted(words)


def poppler(tool, *args):
    cmd = [tool, *args]
    if not shutil.which(tool):
        cmd = ["nix", "shell", "nixpkgs#poppler-utils", "-c", *cmd]
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout


def files(argv):
    if argv and argv[0] == "--staged":
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR",
                              "-z"], cwd=ROOT, capture_output=True, text=True).stdout
        return [ROOT / f for f in out.split("\0") if f]
    if argv:
        return [pathlib.Path(a).resolve() for a in argv]
    return [p for p in ROOT.rglob("*")
            if p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts)]


def main(argv):
    words = blocked_words()
    # A trailing s catches the German genitive (Gretas, Merles).
    word_re = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, words)) + r")s?(?!\w)", re.I)
    folders = [w for w in words if (PRIVATE / w).is_dir()]
    link_re = re.compile(r"\.\./(" + "|".join(map(re.escape, folders)) + r")/|"
                         r"/home/|sync/gh/", re.I)
    repo_re = re.compile(r"mathe-nachhilfe")  # the private repo's name, lower case as a path
    me = pathlib.Path(__file__).resolve()
    findings = 0
    for path in files(argv):
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        if path == me or not path.is_file():
            continue
        if path.suffix == ".pdf":
            sources = [("text", poppler("pdftotext", "-layout", str(path), "-")),
                       ("metadata", poppler("pdfinfo", str(path)))]
        elif path.suffix in TEXT_SUFFIXES or path.name in {"Makefile", ".gitignore"}:
            sources = [("", path.read_text(encoding="utf-8", errors="replace"))]
        else:
            continue
        for kind, text in sources:
            for n, line in enumerate(text.splitlines(), 1):
                if "check_private: allow" in line:
                    continue
                for m in list(word_re.finditer(line)) + list(link_re.finditer(line)) + list(repo_re.finditer(line)):
                    where = f"{rel}:{n}" + (f" ({kind})" if kind else "")
                    print(f"{where}: {m.group(0)!r} in: {line.strip()[:120]}")
                    findings += 1
    if findings:
        print(f"check_private: {findings} finding(s) — nothing private may enter this repo.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
