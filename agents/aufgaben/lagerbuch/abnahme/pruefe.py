"""Acceptance for lagerbuch: pruefe.py SRC. The transcript of spiele.py on SRC against that on ref/; exit 0 or 1."""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))


def spiel(src):
    env = dict(os.environ, PYTHONPATH=src, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    p = subprocess.run([sys.executable, os.path.join(here, "spiele.py")], env=env, capture_output=True, text=True, timeout=40)
    return p.returncode, p.stdout.splitlines(), p.stderr.strip().splitlines()[-1:]


def main():
    rc, ref, err = spiel(os.path.join(here, "ref"))
    if rc != 0 or not ref:
        print("reference failed", err)
        return 2
    rc, got, err = spiel(os.path.abspath(sys.argv[1]))
    for nr, (r, g) in enumerate(zip(ref, got)):
        if r != g:
            print(f"call {nr} differs\nexpected {r[:300]}\ngot      {g[:300]}")
            return 1
    if rc != 0 or len(got) != len(ref):
        print(f"candidate stopped after {len(got)} of {len(ref)} calls", err)
        return 1
    print(f"OK {len(ref)} calls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
