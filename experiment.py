"""Runs 3 versions of edit_file, N times each. login-demo itself is never touched."""
import csv
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import harness

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
PROMPT = "the login test is failing, fix it"
NBSP = "\u00a0"
SOURCE = Path("login-demo").resolve()
WORK = Path("work/login-demo").resolve()  # fresh copy for every run
RUNS = Path("runs")
FIELDS = ["version", "run", "success", "ending", "steps", "prompt_tokens", "missed_edits", "fixed_by"]


def error(old_text):
    return f"Error: '{old_text}' not found in file. Check exact whitespace."


def edit_v1(path, old_text, new_text):
    """Says OK even when nothing changed."""
    target = harness.WORKDIR / path
    target.write_text(target.read_text().replace(old_text, new_text))
    return "OK"


def edit_v2(path, old_text, new_text):
    """Honest, but needs an exact match."""
    target = harness.WORKDIR / path
    content = target.read_text()
    if old_text not in content:
        return error(old_text)
    target.write_text(content.replace(old_text, new_text))
    return "OK"


def edit_v3(path, old_text, new_text):
    """Honest, treats \\u00a0 as a space and ignores spaces at the end of a line."""
    target = harness.WORKDIR / path
    content = target.read_text()
    lines = [re.escape(line.replace(NBSP, " ").rstrip()) for line in old_text.split("\n")]
    pattern = f"[ {NBSP}]*\n".join(lines).replace("\\ ", f"[ {NBSP}]")
    if not re.search(pattern, content):
        return error(old_text)
    target.write_text(re.sub(pattern, lambda _: new_text, content))
    return "OK"


VERSIONS = {"v1": edit_v1, "v2": edit_v2, "v3": edit_v3}
original_run_tool = harness.run_tool


def run_once(version, run):
    if WORK.parent.exists():
        shutil.rmtree(WORK.parent)
    shutil.copytree(SOURCE, WORK, symlinks=True)

    log_dir = RUNS / f"{version}-{run:02d}"
    log_dir.mkdir(parents=True)
    harness.WORKDIR = WORK
    harness.LOG_DIR = log_dir
    harness.MAX_STEPS = 15
    harness.DISPATCH["edit_file"] = VERSIONS[version]

    auth = WORK / "auth.js"
    tool_log = []

    def logged_run_tool(name, args):
        before = auth.read_bytes()
        result = original_run_tool(name, args)
        changed = auth.exists() and auth.read_bytes() != before
        tool_log.append({"name": name, "args": args, "result": result, "auth_changed": changed})
        return result

    harness.run_tool = logged_run_tool
    try:
        answer = harness.run_agent(PROMPT)
        ending = "max_steps" if answer.startswith("Stopped: max steps") else "finished"
    except Exception as err:
        answer, ending = repr(err), "crashed"

    # Check the result outside the harness.
    test = subprocess.run(["npx", "vitest", "run"], cwd=WORK, capture_output=True, text=True)
    test_file = "login.test.js"
    untouched = (WORK / test_file).read_bytes() == (SOURCE / test_file).read_bytes()

    (log_dir / "tools.json").write_text(json.dumps(tool_log, indent=2))
    (log_dir / "answer.txt").write_text(answer)
    shutil.copy(auth, log_dir / "auth.final.js")

    steps = [json.loads(f.read_text()) for f in sorted(log_dir.glob("step_*.json"))]
    edits = [t for t in tool_log if t["name"] == "edit_file" and t["args"].get("path") == "auth.js"]
    changes = [t["name"] for t in tool_log if t["auth_changed"]]
    return {
        "version": version,
        "run": run,
        "success": test.returncode == 0 and untouched,
        "ending": ending,
        "steps": len(steps),
        "prompt_tokens": sum(s["response"]["usage"]["prompt_tokens"] for s in steps),
        "missed_edits": sum(not t["auth_changed"] for t in edits),
        "fixed_by": changes[-1] if changes else "",
    }


if __name__ == "__main__":
    code = (SOURCE / "auth.js").read_text()
    if NBSP not in code or "toLowerCase" in code:
        sys.exit("login-demo/auth.js must have the bug and the \\u00a0 trap.")
    if RUNS.exists():
        sys.exit("runs/ already exists. Rename it first.")
    RUNS.mkdir()

    with open(RUNS / "results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        for run in range(1, N + 1):
            for version in VERSIONS:  # v1, v2, v3, v1, v2, v3, ...
                row = run_once(version, run)
                writer.writerow(row)
                f.flush()
                print("[result]", row)