"""Descriptive composition of declared citation labels; never confidence."""
import hashlib
import json
import math

from citation_flow import lower_citations
from evidence_flow import LABELS

SCHEMA = "willay.citation-composition/v1"
DECIMAL_PLACES = 12


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _result(status, reason, binding=None, outputs=None):
    return {"schema": SCHEMA, "status": status, "reason": reason,
            "citation_binding_sha256": binding,
            "outputs": [] if outputs is None else outputs,
            "measurement_verified": False, "proof_verified": False,
            "production_authority": False}


def describe_citations(documents, spans, groups, outputs):
    """Run the actual lowerer, then count each selected source once per output.

    H describes only the distribution of caller-declared label classes.
    It does not describe factual uncertainty, answer quality or authority.
    A malformed or missing citation yields HOLD without composition numbers.
    Retained unavailable declarations remain HOLD, even if H is zero.
    """
    checked = lower_citations(documents, spans, groups, outputs)
    if checked["status"] == "HOLD" and checked["reason"] != "UNAVAILABLE_SUPPORT":
        return _result("HOLD", checked["reason"])
    if checked["status"] not in ("STATIC_CHECKED_UNQUALIFIED", "HOLD"):
        return _result("HOLD", "UNKNOWN_CITATION_STATUS")

    labels = {row["source_id"]: row["declared_label"]
              for row in checked["selected_source_declarations"]}
    reports = []
    for output in sorted(checked["outputs"], key=lambda row: row["id"]):
        source_ids = set(output["source_ids"])
        if not source_ids or not source_ids <= labels.keys():
            return _result("HOLD", "UNRESOLVED_COMPOSITION")
        histogram = {label: 0 for label in sorted(LABELS)}
        for source_id in source_ids:
            histogram[labels[source_id]] += 1
        denominator = len(source_ids)
        entropy = math.fsum(
            -(count / denominator) * math.log2(count / denominator)
            for count in histogram.values() if count)
        reports.append({
            "id": output["id"],
            "status": output["status"],
            "contains_unavailable": output["contains_unavailable"],
            "unique_source_count": denominator,
            "declared_label_counts": histogram,
            "shannon_bits": round(entropy, DECIMAL_PLACES),
        })

    result = _result(checked["status"], checked["reason"],
                     checked["binding_sha256"], reports)
    result["report_sha256"] = hashlib.sha256(
        SCHEMA.encode("ascii") + b"\0" + _canonical(result)).hexdigest()
    return result
