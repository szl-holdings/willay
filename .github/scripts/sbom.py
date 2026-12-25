"""Bind a Trivy CycloneDX report to HEAD and all committed Python sources."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.parse import quote


def git(*args):
    return subprocess.check_output(["git", *args])


def sources(revision):
    for row in git("ls-tree", "-rz", revision).split(b"\0"):
        if not row.endswith(b".py"):
            continue
        info, path = row.split(b"\t", 1)
        mode, kind, oid = info.split()
        if mode not in (b"100644", b"100755") or kind != b"blob":
            raise ValueError("expected regular Python source")
        data = git("cat-file", "blob", oid.decode())
        if data.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
            raise ValueError("cannot inventory LFS pointer as Python source")
        yield path.decode("utf-8"), hashlib.sha256(data).hexdigest()


def enrich(scan, revision, files):
    if (scan["bomFormat"], scan["specVersion"]) != ("CycloneDX", "1.6"):
        raise ValueError("expected CycloneDX 1.6")
    scan["version"] = scan.get("version", 1) + 1
    tools = scan["metadata"].setdefault("tools", {})
    tools.setdefault("components", []).append({
        "type": "application", "name": "willay/.github/scripts/sbom.py", "version": revision,
    })
    root = scan["metadata"]["component"]
    root["name"] = "szl-holdings/willay"
    root["version"] = revision
    components = scan["components"]
    if not isinstance(components, list):
        raise ValueError("invalid component list")
    refs = {c["bom-ref"] for c in [root, *components]}
    if len(refs) != len(components) + 1:
        raise ValueError("duplicate component reference")
    links, = (d for d in scan["dependencies"] if d["ref"] == root["bom-ref"])
    if not files:
        raise ValueError("no tracked Python sources")
    for name, digest in files:
        ref = "source:" + quote(name)
        if ref in refs:
            raise ValueError("source reference collision")
        refs.add(ref)
        components.append({"type": "file", "bom-ref": ref, "name": name,
                           "hashes": [{"alg": "SHA-256", "content": digest}]})
        links.setdefault("dependsOn", []).append(ref)
    return scan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("scan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    revision = git("rev-parse", "HEAD").decode().strip()
    scan = json.loads(args.scan.read_bytes())
    report = enrich(scan, revision, list(sources(revision)))
    if args.verify:
        if json.loads(args.output.read_bytes()) != report:
            raise SystemExit("SBOM differs from Trivy input and committed sources")
    else:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
