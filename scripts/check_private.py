#!/usr/bin/env python3
"""Refuse anything private in this public repository.

  scripts/check_private.py            check every file in the working tree
  scripts/check_private.py --staged   check only files staged for commit (pre-commit hook)
  scripts/check_private.py FILE …     check these files

Kept in learning-tools; every public repository calls it from its hooks.

The blocked words are not stored in any public repository. The repository being checked
(the git top level of the current directory) names their sources in its file
.check-private, one per line, paths relative to that top level, ~ allowed:

  words FILE                  every line of FILE is a blocked word (# starts a comment)
  word WORD                   WORD itself is blocked, as written (case matters), e.g. the
                              name of a private repository as it appears in a path
  folders DIR [except A B …]  every top-level folder name in DIR is blocked, apart from
                              .git and the names after except; links into these folders too

A missing .check-private, or a FILE or DIR it names that does not exist, makes the check
fail rather than pass silently. The file .check-private itself is not checked.

  scripts/check_private.py --print-words   print the blocked words (not those from word), one per line
                                           (used by scripts/publish.sh)

Also refused: local paths (/home/…, sync/gh), and PDFs whose text or metadata contain a
blocked word. PDFs are read with pdftotext/pdfinfo from poppler-utils if they are on the
PATH, otherwise via `nix shell nixpkgs#poppler-utils`.

A line containing the marker `check_private: allow` is skipped, for code that itself
searches for local paths.
"""
import os, pathlib, re, shutil, subprocess, sys

def toplevel():
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if out.returncode:
        sys.exit("check_private: not inside a git repository")
    return pathlib.Path(out.stdout.strip())


ROOT = toplevel()
CONFIG = ROOT / ".check-private"
SKIP_DIRS = {".git", "build"}
TEXT_SUFFIXES = {".tex", ".org", ".md", ".py", ".sh", ".lua", ".html", ".tsv", ".list",
                 ".txt", ".bib", ".gitignore", ""}


def config():
    """Blocked words, and the folders whose names they partly are."""
    if not CONFIG.is_file():
        sys.exit(f"check_private: {CONFIG} not found; it names the blocklists")
    words, folders, exact = set(), set(), set()
    for n, line in enumerate(CONFIG.read_text().splitlines(), 1):
        line = line.split("#", 1)[0].split()
        if not line:
            continue
        kind, args = line[0], line[1:]
        where = f"{CONFIG.name}:{n}"
        if kind == "word" and len(args) == 1:
            exact.add(args[0])
            continue
        if kind not in {"words", "folders"} or not args:
            sys.exit(f"check_private: {where}: cannot read this line")
        path = (ROOT / pathlib.Path(args[0]).expanduser()).resolve()
        if kind == "words":
            if not path.is_file():
                sys.exit(f"check_private: {where}: blocklist {args[0]} not found")
            for w in path.read_text().splitlines():
                w = w.split("#", 1)[0].strip()
                if w:
                    words.add(w)
        else:
            if not path.is_dir():
                sys.exit(f"check_private: {where}: folder {args[0]} not found")
            keep = set(args[2:]) if args[1:2] == ["except"] else set()
            if args[1:] and args[1] != "except":
                sys.exit(f"check_private: {where}: expected 'except' after the folder")
            names = {d.name for d in path.iterdir()
                     if d.is_dir() and not d.name.startswith(".") and d.name not in keep}
            words |= names
            folders |= names
    if not words and not exact:
        sys.exit("check_private: no blocked words found")
    return sorted(words), sorted(folders), sorted(exact)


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
    words, folders, exact = config()
    if argv == ["--print-words"]:
        print("\n".join(words))  # not the exact words: publish.sh matches ignoring case
        return 0
    # A trailing s catches the German genitive.
    word_re = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, words)) + r")s?(?!\w)"
                         if words else r"(?!)", re.I)
    exact_re = re.compile("|".join(map(re.escape, exact)) or r"(?!)")
    link_re = re.compile((r"\.\./(" + "|".join(map(re.escape, folders)) + r")/|"
                          if folders else "") + r"/home/|sync/gh/", re.I)
    me = pathlib.Path(__file__).resolve()
    findings = 0
    for path in files(argv):
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        if path in (me, CONFIG) or not path.is_file():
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
                for m in list(word_re.finditer(line)) + list(link_re.finditer(line)) + list(exact_re.finditer(line)):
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
