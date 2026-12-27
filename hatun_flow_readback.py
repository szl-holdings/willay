"""Local declaration-only Willay readback proposal, not a Hatun server or signature."""
import argparse
import hashlib
import json
import os
import stat
import sys

from evidence_flow import check_flow, MAX_BYTES

SCHEMA = "willay.hatun-evidence-readback/v1"
CANON = "python-json-ascii-sorted-compact-v1"
MAX_RESPONSE_BYTES = 64 * 1024
MAX_RESPONSE_DEPTH = 16
DOMAIN = (SCHEMA + "\0body\0").encode("ascii")


class ReadbackError(ValueError):
    pass


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _flags():
    return {"measurement_verified": False, "proof_verified": False,
            "signature_verified": False, "identity_verified": False,
            "freshness_verified": False, "production_authority": False}


def _body(raw):
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise ReadbackError("INPUT_BYTE_LIMIT")
    result = check_flow(raw)
    return {"schema": SCHEMA, "canonicalization": CANON,
            "input": {"raw_size": len(raw), "raw_sha256": _sha(raw)},
            "flow_result": result, "verification": _flags()}


def emit_readback(raw):
    """Bind exact raw input and recomputed static graph result, without signing."""
    body = _body(raw)
    envelope = dict(body, readback_sha256=_sha(DOMAIN + _canon(body)))
    if len(_canon(envelope)) > MAX_RESPONSE_BYTES:
        raise ReadbackError("RESPONSE_BYTE_LIMIT")
    return envelope


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ReadbackError("DUPLICATE_RESPONSE_KEY")
        obj[key] = value
    return obj


def _integer(token):
    # The only integer in a legitimate transport is the bounded raw size.
    if not token.isascii() or not token.isdecimal() or len(token) > 5:
        raise ReadbackError("INVALID_RESPONSE_NUMBER")
    n = int(token)
    if n > MAX_BYTES:
        raise ReadbackError("INVALID_RESPONSE_NUMBER")
    return n


def _reject(_):
    raise ReadbackError("INVALID_RESPONSE_NUMBER")


def _response_depth(raw):
    depth = 0
    quoted = escaped = False
    for ch in raw:
        if quoted:
            if escaped:
                escaped = False
            elif ch == 92:
                escaped = True
            elif ch == 34:
                quoted = False
        elif ch == 34:
            quoted = True
        elif ch in (91, 123):
            depth += 1
            if depth > MAX_RESPONSE_DEPTH:
                raise ReadbackError("RESPONSE_DEPTH_LIMIT")
        elif ch in (93, 125):
            depth -= 1


def verify_readback(raw, transported):
    """Return only a bounded local comparison; no authority even if it matches."""
    expected = emit_readback(raw)
    if type(transported) is not bytes or not 0 < len(transported) <= MAX_RESPONSE_BYTES:
        raise ReadbackError("INVALID_RESPONSE_SIZE")
    try:
        _response_depth(transported)
        received = json.loads(transported.decode("utf-8"), object_pairs_hook=_unique,
                              parse_int=_integer, parse_float=_reject, parse_constant=_reject)
        # Canonical byte equality (not Python dict equality: False == 0).
        # Exact field set, nested value types, ordering of lists and all digests.
        if _canon(received) != _canon(expected):
            raise ReadbackError("READBACK_MISMATCH")
    except ReadbackError:
        raise
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise ReadbackError("INVALID_RESPONSE_JSON") from None
    result = expected["flow_result"]
    return {"schema": SCHEMA, "status": ("MATCH_UNQUALIFIED" if
            result["status"] == "STATIC_CHECKED_UNQUALIFIED" else "MATCHED_FLOW_HOLD"),
            "input": expected["input"], "ir_sha256": result["ir_sha256"],
            "readback_sha256": expected["readback_sha256"], "verification": _flags()}


def _bounded(stream, limit):
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise ReadbackError("BYTE_LIMIT")
    return data


def _file(path, limit):
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ReadbackError("UNADMITTED_FILE")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            return _bounded(stream, limit)
    finally:
        os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("emit", help="read bounded raw IR from stdin; write JSON envelope")
    verify = sub.add_parser("verify", help="compare local response against exact saved input")
    verify.add_argument("--input", required=True)
    verify.add_argument("--response", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "emit":
            envelope = emit_readback(_bounded(sys.stdin.buffer, MAX_BYTES))
            ok = envelope["flow_result"]["status"] == "STATIC_CHECKED_UNQUALIFIED"
        else:
            envelope = verify_readback(_file(args.input, MAX_BYTES),
                                       _file(args.response, MAX_RESPONSE_BYTES))
            ok = envelope["status"] == "MATCH_UNQUALIFIED"
    except (ReadbackError, OSError):
        envelope = {"schema": SCHEMA, "status": "HOLD",
                    "reason": "READBACK_UNAVAILABLE", "verification": _flags()}
        ok = False
    sys.stdout.buffer.write(_canon(envelope) + b"\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
