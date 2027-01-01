#!/usr/bin/env python3
"""rules-insert.py: put one section file into a rules file, or take it out.

Usage: rules-insert.py <rules file> <section file> [--remove]

- Section file line 1 is a heading "# <title> (<tag>)". Key = line 1 up to the first " (".
- A block in the rules file starts at a line that starts with the key and ends
  before the next line that starts "# " (or at the end of the file).
- Present: the block is replaced by the section. Absent: the section is added at
  the end after one blank line. No change: prints "same".
- The lines that start "@~/" must still be there after the change, else no write, exit 3.
- Write = temp file in the same folder + rename.
Prints one word: inserted, replaced, same or removed.
"""
import os
import sys
import tempfile

IMPORT_LINES = 3


def die(msg, code):
    sys.stderr.write("rules-insert: " + msg + "\n")
    sys.exit(code)


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def section_key(section_text):
    first = section_text.split("\n", 1)[0].rstrip("\r")
    if not first.startswith("# "):
        die("section line 1 is not a heading", 2)
    idx = first.find(" (")
    return first[:idx] if idx > 0 else first


def find_block(lines, key):
    """Return (start, end) line indexes of the block, end exclusive, trailing blanks left out."""
    start = None
    for i, line in enumerate(lines):
        if line.startswith(key):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("# "):
            end = j
            break
    while end > start + 1 and lines[end - 1].strip() == "":
        end -= 1
    return start, end


def at_lines(lines):
    return [ln for ln in lines if ln.startswith("@~/")]


def write_atomic(path, text):
    folder = os.path.dirname(os.path.abspath(path))
    mode = None
    try:
        mode = os.stat(path).st_mode & 0o7777
    except OSError:
        pass
    fd, tmp = tempfile.mkstemp(prefix=".rules-insert-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv):
    args = [a for a in argv if a != "--remove"]
    remove = "--remove" in argv
    if len(args) != 2:
        die("usage: rules-insert.py <rules file> <section file> [--remove]", 2)
    rules_path, section_path = args
    try:
        old = read_text(rules_path)
        section = read_text(section_path)
    except OSError as exc:
        die("cannot read: %s" % exc, 2)
    key = section_key(section)
    body = section.rstrip("\r\n") + "\n"
    lines = old.splitlines(True)
    block = find_block(lines, key)

    if remove:
        if block is None:
            print("same")
            return 0
        start, end = block
        rest_before = lines[:start]
        rest_after = lines[end:]
        # drop the one blank line that separated the block from the text above
        if rest_before and rest_before[-1].strip() == "" and (
                not rest_after or all(ln.strip() == "" for ln in rest_after)):
            rest_before = rest_before[:-1]
        if rest_after and all(ln.strip() == "" for ln in rest_after):
            rest_after = []
        new = "".join(rest_before + rest_after)
        word = "removed"
    elif block is None:
        new = old
        if new and not new.endswith("\n"):
            new += "\n"
        if new:
            new += "\n"
        new += body
        word = "inserted"
    else:
        start, end = block
        new = "".join(lines[:start]) + body + "".join(lines[end:])
        word = "replaced"

    if new == old:
        print("same")
        return 0
    new_lines = new.splitlines()
    for ln in at_lines([x.rstrip("\r\n") for x in lines]):
        if ln not in new_lines:
            die("an @~/ import line would be lost: " + ln, 3)
    if len(at_lines(new_lines)) < IMPORT_LINES:
        die("fewer than %d @~/ import lines; no write" % IMPORT_LINES, 3)
    write_atomic(rules_path, new)
    print(word)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
