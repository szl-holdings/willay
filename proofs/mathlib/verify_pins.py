"""Verify the copied Quartet lock and exact source checkouts; no provider calls.

Only the `fetch` command clones the reviewed public dependencies in a disposable
CI checkout. The other commands are local and fail closed.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

LOCK_BLOB = "29125b84f8deebc99b7f13fe159377a07fa36a9b"
PIN = "56a005855ea17e0b0958f73ec801ae140b0a1679"
ROOT = Path(__file__).resolve().parent
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null",
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
FOUNDATIONS = {"propext", "Classical.choice", "Quot.sound"}
THEOREMS = {"mem_join", "no_new_measured", "unavailable_retained"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(path, *args):
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null",
                           "-c", "protocol.file.allow=never", "-C", str(path),
                           *args], env=GIT_ENV, check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def lock():
    raw = (ROOT / "lake-manifest.json").read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
    require(blob == LOCK_BLOB, "Quartet lock differs from reviewed exact Git blob")
    require((ROOT / "lean-toolchain").read_bytes() == b"leanprover/lean4:v4.35.0\n",
            "Lean toolchain pin changed")
    doc = json.loads(raw)
    require(doc["packagesDir"] == ".lake/packages", "unexpected package path")
    rows = doc["packages"]
    require(len(rows) == 9, "unexpected dependency count")
    require(len({r["name"] for r in rows}) == len(rows), "duplicate package")
    require(next(r["rev"] for r in rows if r["name"] == "mathlib") == PIN,
            "mathlib pin changed")
    for row in rows:
        require(row["type"] == "git" and row["subDir"] is None,
                "unexpected dependency type")
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", row["name"]),
                "invalid dependency path")
        require(re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",
                             row["url"]), "unapproved dependency host")
        require(re.fullmatch(r"[0-9a-f]{40}", row["rev"]), "invalid commit pin")
    print("Quartet lock sha256", hashlib.sha256(raw).hexdigest())
    return rows


def check_sources(rows):
    for row in rows:
        p = ROOT / ".lake" / "packages" / row["name"]
        require(p.is_dir() and not p.is_symlink() and (p / ".git").exists(),
                f"missing source: {row['name']}")
        require(git(p, "rev-parse", "HEAD") == row["rev"], "dependency HEAD changed")
        require(git(p, "remote", "get-url", "origin") == row["url"],
                "dependency origin changed")
        git(p, "diff", "--quiet")
        git(p, "diff", "--cached", "--quiet")
        print("source pin", row["name"], row["rev"])


def fetch(rows):
    root = ROOT / ".lake" / "packages"
    require(not root.exists(), "fetch requires fresh isolated package directory")
    root.mkdir(parents=True)
    for row in rows:
        p = root / row["name"]
        p.mkdir()
        git(p, "init", "-q")
        git(p, "remote", "add", "origin", row["url"])
        git(p, "fetch", "--depth=1", "--no-tags", "origin", row["rev"])
        git(p, "checkout", "--detach", row["rev"])
    check_sources(rows)


def audit(text):
    require("sorryAx" not in text and "declaration uses 'sorry'" not in text,
            "unfinished Lean proof")
    reports = {}
    for line in text.splitlines():
        if "'WillayMathlib." not in line:
            continue
        m = (re.fullmatch(r"'WillayMathlib\.(\w+)' depends on axioms: \[([^\]]*)\]", line)
             or re.fullmatch(r"'WillayMathlib\.(\w+)' does not depend on any axioms", line))
        require(m is not None, "unexpected named axiom report format")
        name = m.group(1)
        require(name in THEOREMS and name not in reports, "unexpected/duplicate theorem")
        axioms = {x.strip() for x in (m.group(2) if m.lastindex == 2 else "").split(",")
                  if x.strip()}
        require(axioms <= FOUNDATIONS, "unreviewed Lean axiom")
        reports[name] = axioms
    require(set(reports) == THEOREMS, "missing exact named axiom reports")
    print("Three named mathlib axiom reports accepted; not a runtime refinement")


def self_test():
    lines = [f"'WillayMathlib.{n}' depends on axioms: [propext]" for n in sorted(THEOREMS)]
    audit("\n".join(lines))
    for bad in (lines[:-1], lines + [lines[0]], [line.replace("propext", "customAxiom")
                for line in lines], [line.replace("propext", "sorryAx") for line in lines]):
        try:
            audit("\n".join(bad))
        except RuntimeError:
            pass
        else:
            raise RuntimeError("axiom audit self-test admitted a bad fixture")
    print("Synthetic audit parser cases passed; not kernel proof")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) >= 2 else ""
    if mode == "lock" and len(sys.argv) == 2:
        lock()
    elif mode == "fetch" and len(sys.argv) == 2:
        fetch(lock())
    elif mode == "check" and len(sys.argv) == 2:
        check_sources(lock())
    elif mode == "audit" and len(sys.argv) == 3:
        audit(Path(sys.argv[2]).read_text())
    elif mode == "self-test" and len(sys.argv) == 2:
        self_test()
    else:
        raise SystemExit("usage: verify_pins.py lock|fetch|check|audit LOG|self-test")
