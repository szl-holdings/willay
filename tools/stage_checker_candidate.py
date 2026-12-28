#!/usr/bin/env python3
"""Stage one immutable, tested Willay wheel for review. No uploads or signing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "560dc7538e4b11e4f27b1ec071fb36db28cc6628"
WHEEL = "szl_willay_evidence-0.1.0+g560dc7538e4b-py3-none-any.whl"
FILES = ("readable_flow.py", "evidence_flow.py", "LICENSE", "NOTICE",
         "pyproject.toml", "CHECKER_PACKAGE.md")
SHA40 = re.compile(r"[0-9a-f]{40}")
RESULT = re.compile(
    r"^checked " + re.escape(WHEEL) + r" sha256=([0-9a-f]{64}) source="
    + SOURCE + r" python=[^\s]+ platform=[^\s]+ tools=\{[^\n]+\}$",
    re.MULTILINE,
)
LOCK_SHA256 = "0a580887b170b4cbd2703583e392e6388cfa15b59f96498524df30333f48c9c8"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tested_digest(path):
    with path.open("rb") as file:
        raw = file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("TEST_LOG_TOO_LARGE")
    matches = RESULT.findall(raw.decode("utf-8", errors="strict"))
    if len(matches) != 1 or matches[0] == "0" * 64:
        raise ValueError("TEST_EVIDENCE_UNBOUND")
    return matches[0]


def matching_digest(normal, optimized):
    a, b = tested_digest(normal), tested_digest(optimized)
    if a != b:
        raise ValueError("TEST_ARTIFACT_MISMATCH")
    return a


def stage_candidate(normal, optimized, checkout, output):
    expected = matching_digest(normal, optimized)
    if not SHA40.fullmatch(checkout):
        raise ValueError("CHECKOUT_ID_INVALID")
    if output.exists():
        raise ValueError("OUTPUT_ALREADY_EXISTS")
    if digest(ROOT / "build-toolchain.lock") != LOCK_SHA256:
        raise ValueError("BUILD_LOCK_MISMATCH")
    # The build uses the same qualified interpreter/tools as the two tests.
    # Keep the workspace private and pass no inherited provider credentials.
    with tempfile.TemporaryDirectory(prefix="willay-stage-") as temp:
        root = Path(temp)
        source, dist, home = (root / x for x in ("src", "dist", "home"))
        for p in (source, dist, home):
            p.mkdir()
        for name in FILES:
            shutil.copyfile(ROOT / name, source / name)
        env = {"PATH": os.defpath, "HOME": str(home), "PIP_NO_INDEX": "1",
               "PIP_CONFIG_FILE": os.devnull, "PIP_NO_CACHE_DIR": "1",
               "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONNOUSERSITE": "1",
               "SOURCE_DATE_EPOCH": "1798416000", "TMP": str(root), "TEMP": str(root)}
        subprocess.run([sys.executable, "-I", "-m", "pip", "wheel", "--no-index",
                        "--no-deps", "--no-cache-dir", "--no-build-isolation",
                        "-w", str(dist), str(source)],
                       cwd=root, env=env, check=True, timeout=90)
        if {p.name for p in dist.iterdir()} != {WHEEL}:
            raise ValueError("CANDIDATE_FILES_UNEXPECTED")
        wheel = dist / WHEEL
        if digest(wheel) != expected:
            raise ValueError("CANDIDATE_DIFFERS_FROM_TESTED_WHEEL")
        output.mkdir(mode=0o700, parents=False, exist_ok=False)
        shutil.copyfile(wheel, output / WHEEL)
        record = {
            "schema": "szl.willay.checker-candidate/v1",
            "status": "REVIEW_CANDIDATE",
            "execution_authority": "NONE",
            "checker_source_revision": SOURCE,
            "packaging_checkout_revision": checkout,
            "wheel": WHEEL,
            "sha256": expected,
            "bytes": wheel.stat().st_size,
            "normal_test_log_sha256": digest(normal),
            "optimized_test_log_sha256": digest(optimized),
            "build_lock_sha256": LOCK_SHA256,
            "python": platform.python_version(),
            "platform": platform.system(),
        }
        (output / "manifest.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return record


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--normal", type=Path, required=True)
    p.add_argument("--optimized", type=Path, required=True)
    p.add_argument("--checkout", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(stage_candidate(args.normal, args.optimized, args.checkout, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
