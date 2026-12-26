"""melden.sh calls the CLI without tools, without settings and without the MCP servers of the account. A stand-in for `claude`
keeps the arguments it was called with; no model is called."""
import json
import os
import subprocess
from pathlib import Path

AGENTS = Path(__file__).resolve().parent.parent / "agents"
STAND_IN = """#!/usr/bin/env python3
import json, os, sys
json.dump(sys.argv[1:], open(os.environ["ARGUMENTS"], "w"))
print(json.dumps({"is_error": False, "result": "{}", "session_id": "x"}))
"""


def test_only_the_question_goes_to_the_model(tmp_path):
    (tmp_path / "bin").mkdir()
    cli = tmp_path / "bin" / "claude"
    cli.write_text(STAND_IN)
    cli.chmod(0o755)
    prompts = tmp_path / "fragen" / "prompts"
    prompts.mkdir(parents=True)
    (prompts / "a.txt").write_text("the question")
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "ARGUMENTS": str(tmp_path / "args.json"),
           "ASE_LAUF": "test", "ASE_KOSTEN": "0 USD, no model", "ASE_SYSTEMTEXT": ""}
    subprocess.run(["bash", str(AGENTS / "melden.sh"), "1", str(tmp_path / "out"), str(tmp_path / "fragen"), "haiku", "a"], env=env, check=True)
    args = json.loads((tmp_path / "args.json").read_text())
    assert args[:2] == ["-p", "the question"]
    assert "--strict-mcp-config" in args and "--mcp-config" not in args, "the MCP servers of the account are not shut out"
    for option in ("--setting-sources", "--tools", "--system-prompt"):
        assert args[args.index(option) + 1] == "", option
