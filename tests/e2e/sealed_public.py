"""Write the public.json of a small sealed round to the path given (for tests/e2e/site.spec.js):
three suppliers commit in the order carla, acme, bora with the same prices and a lump sum, so the
tie rule decides and only carla wins."""
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction import cli  # noqa: E402
from test_sealed import AUCTION, bid  # noqa: E402


def run(*argv) -> None:
    out = io.StringIO()
    if cli.main([str(a) for a in argv], out=out, err=out) != 0:
        raise SystemExit(f"{argv[0]}: {out.getvalue()}")


def main(target: Path) -> None:
    d = Path(tempfile.mkdtemp())
    a, log = d / "auction.json", d / "log.json"
    a.write_text(json.dumps(AUCTION))
    for b in ("carla", "acme", "bora"):
        bd, out = d / "bids" / b, d / "out" / b
        bd.mkdir(parents=True)
        (bd / "bid.json").write_text(json.dumps(bid(b, 5000)))
        run("confirm", a, bd / "bid.json", bd / "confirm.txt")
        run("commit", a, bd / "bid.json", out)
        run("receive", a, log, out / "commit.json", out / "receipt.json")
        (bd / "nonce.txt").write_text((out / "nonce.txt").read_text())
    run("seal-log", a, log)
    run("close", a, d / "bids", d / "round.json", log)
    run("solve", a, d / "round.json", d / "award.json")
    run("publish", a, d / "round.json", d / "award.json", target, log)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
