"""Offline declared-revision citation lowering; no retrieval or authority."""
from dataclasses import dataclass
import hashlib
import json
import re

from evidence_flow import (
    SCHEMA, MAX_BYTES, MAX_INPUTS, MAX_NODES, MAX_OUTPUTS, MAX_FANIN,
    LABELS, IDENT, check_flow,
)

MAX_DOCUMENTS = 32
MAX_DOCUMENT_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 1024 * 1024
MAX_BINDING_BYTES = 2 * 1024 * 1024
BINDING_SCHEMA = "willay.citation-binding/v1"
HEX = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Document:
    id: str
    revision: str  # lowercase SHA256 of the exact UTF-8 document bytes
    raw: bytes


@dataclass(frozen=True)
class Span:
    id: str
    document: str
    revision: str
    start: int
    end: int
    sha256: str
    label: str


@dataclass(frozen=True)
class Group:
    """Hierarchy/navigation only; never a leaf or a generated citation."""
    id: str
    refs: tuple[str, ...]


class Invalid(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise Invalid(reason)


def _id(value):
    _require(type(value) is str and IDENT.fullmatch(value) is not None,
             "INVALID_ID")
    return value


def _sha(value):
    _require(type(value) is str and HEX.fullmatch(value) is not None,
             "INVALID_DIGEST")
    return value


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _tuple(value, min_size, max_size):
    _require(type(value) is tuple and min_size <= len(value) <= max_size,
             "INVALID_BOUND")


def _result(reason, ir=None, outputs=()):
    return {"status": "HOLD" if reason else "STATIC_CHECKED_UNQUALIFIED",
            "reason": reason, "ir_sha256": ir, "outputs": list(outputs),
            "measurement_verified": False, "proof_verified": False,
            "production_authority": False}


def lower_citations(documents, spans, groups, outputs):
    """Validate immutable byte bindings, then lower to the existing checker.

    Input tuples are caller declarations. No network, summaries, content
    generation, identity authenticity, or factual entailment is verified.
    Group references must be backward and distinct. A span's stable citation
    ID binds document identity, revision, byte interval and exact span digest.
    Duplicate paths to the same declared span collapse deterministically.
    """
    try:
        _tuple(documents, 1, MAX_DOCUMENTS)
        _tuple(spans, 1, MAX_INPUTS)
        _tuple(groups, 0, MAX_NODES)
        _tuple(outputs, 1, MAX_OUTPUTS)
        docs = {}
        total = 0
        for doc in documents:
            _require(type(doc) is Document, "INVALID_DOCUMENT")
            name = _id(doc.id)
            _require(name not in docs, "DUPLICATE_DOCUMENT")
            _sha(doc.revision)
            _require(type(doc.raw) is bytes and
                     0 < len(doc.raw) <= MAX_DOCUMENT_BYTES,
                     "INVALID_DOCUMENT_SIZE")
            total += len(doc.raw)
            _require(total <= MAX_TOTAL_BYTES, "DOCUMENT_BUDGET")
            _require(_hash(doc.raw) == doc.revision, "REVISION_MISMATCH")
            doc.raw.decode("utf-8", errors="strict")
            docs[name] = doc

        inputs, nodes, source_ids, leaves = [], [], {}, {}
        for span in spans:
            _require(type(span) is Span, "INVALID_SPAN")
            name = _id(span.id)
            _require(name not in source_ids, "DUPLICATE_DEFINITION")
            _require(type(span.label) is str and span.label in LABELS,
                     "INVALID_LABEL")
            doc = docs.get(_id(span.document))
            _require(doc is not None, "MISSING_DOCUMENT")
            _require(_sha(span.revision) == doc.revision, "STALE_REVISION")
            _require(type(span.start) is int and type(span.end) is int and
                     0 <= span.start < span.end <= len(doc.raw),
                     "INVALID_INTERVAL")
            raw = doc.raw[span.start:span.end]
            raw.decode("utf-8", errors="strict")
            _require(_sha(span.sha256) == _hash(raw), "SPAN_MISMATCH")
            source = _hash(_canonical({"document": doc.id,
                "revision": span.revision, "start": span.start,
                "end": span.end, "sha256": span.sha256}))
            _require(source not in leaves, "DUPLICATE_SPAN_IDENTITY")
            leaves[source] = {"source_id": source, "leaf_id": name,
                              "declared_label": span.label}
            source_ids[name] = frozenset({source})
            inputs.append({"id": name, "label": span.label})

        for group in groups:
            _require(type(group) is Group, "INVALID_GROUP")
            name = _id(group.id)
            _require(name not in source_ids, "DUPLICATE_DEFINITION")
            _tuple(group.refs, 1, MAX_FANIN)
            refs = tuple(_id(ref) for ref in group.refs)
            # Repeated citation paths are permitted, not duplicate direct edges.
            _require(len(set(refs)) == len(refs), "DUPLICATE_EDGE")
            _require(all(ref in source_ids for ref in refs), "MISSING_SUPPORT")
            source_ids[name] = frozenset().union(*(source_ids[r] for r in refs))
            nodes.append({"id": name, "op": "alias" if len(refs) == 1 else "combine",
                          "refs": list(refs), "effects": []})

        refs = tuple(_id(ref) for ref in outputs)
        _require(len(set(refs)) == len(refs), "DUPLICATE_OUTPUT")
        _require(all(ref in source_ids for ref in refs), "MISSING_SUPPORT")
        ir = _canonical({"schema": SCHEMA, "inputs": inputs,
                         "nodes": nodes, "outputs": list(refs)})
        _require(len(ir) <= MAX_BYTES, "IR_BUDGET")
        checked = check_flow(ir)
        _require(checked["status"] == "STATIC_CHECKED_UNQUALIFIED",
                 "FLOW_REFUSED")
        result = []
        for ref, report in zip(refs, checked["outputs"], strict=True):
            sources = sorted(source_ids[ref])
            labels = sorted({leaves[source]["declared_label"] for source in sources})
            _require(report["id"] == ref and report["source_labels"] == labels
                     and report["contains_unavailable"] == ("Unavailable" in labels),
                     "FLOW_MAPPING_MISMATCH")
            result.append({"id": ref, "source_ids": sources,
                           "source_labels": labels,
                           "contains_unavailable": report["contains_unavailable"],
                           "status": "HOLD" if report["contains_unavailable"]
                                     else "STATIC_CHECKED_UNQUALIFIED"})
        # The existing IR digest covers label graph, not source-byte bindings.
        # Bind both separately via the canonical per-output source ID mapping.
        selected = sorted({source for report in result
                           for source in report["source_ids"]})
        declarations = [leaves[source] for source in selected]
        binding_raw = _canonical({"schema": BINDING_SCHEMA,
                                  "ir_sha256": checked["ir_sha256"],
                                  "outputs": result,
                                  "selected_source_declarations": declarations})
        _require(len(binding_raw) <= MAX_BINDING_BYTES, "BINDING_BUDGET")
        binding = _hash(BINDING_SCHEMA.encode("ascii") + b"\0" + binding_raw)
        reason = "UNAVAILABLE_SUPPORT" if any(
            r["contains_unavailable"] for r in result) else None
        response = dict(_result(reason, checked["ir_sha256"], result),
                        binding_schema=BINDING_SCHEMA, binding_sha256=binding,
                        selected_source_declarations=declarations)
        _require(len(_canonical(response)) <= MAX_BINDING_BYTES, "BINDING_BUDGET")
        return response
    except Invalid as err:
        return _result(str(err))
    except UnicodeError:
        return _result("INVALID_UTF8")
