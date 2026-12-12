#!/usr/bin/env python3
"""Which model names the raw answers of a trial carry. No model call.

    git show origin/rohdaten:agents/rohdaten/v42.tgz | python3 agents/modellnamen.py v42

Reads one archive of raw answers from standard input and prints, for every model name found in it, the number of
files that name it. Written for the article's statement of the model versions (2026-12-12): in the archives of
trials 35 to 58 the only names are claude-haiku-5-5, claude-sonnet-5-5 and claude-opus-5-5, none with a date; the
archive of trial 44 holds no answers of the second provider (they are on the author's computer).
"""
import collections
import io
import re
import sys
import tarfile

NAME = re.compile(r"claude-[a-z]+-[0-9][a-z0-9.\-]*|gemini-[a-z0-9.\-]+")


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    count, files = collections.Counter(), 0
    with tarfile.open(fileobj=io.BytesIO(sys.stdin.buffer.read()), mode="r:gz") as archive:
        for member in archive:
            if not member.isfile():
                continue
            files += 1
            text = archive.extractfile(member).read().decode("utf-8", "replace")
            for name in set(NAME.findall(text)):
                count[name] += 1
    print(f"{argv[0]}: {files} files; " + ("; ".join(f"{name} in {n}" for name, n in sorted(count.items())) or "no model name"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
