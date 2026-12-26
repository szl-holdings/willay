"""Phase-learn receipt ingestion and propose-only two-rep planning.

This module measures ingestion only. Training claims in a source receipt remain
REPORTED until independently verified. No live trainer, weights, or gates change.
"""
import hashlib
import json

from willay import Measured, Synthetic, Unavailable, willay


def _hash(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@willay
def ingest_phase_learn_receipt(receipt):
    """Measure receipt ingestion without promoting source training claims."""
    if not isinstance(receipt, dict):
        return Unavailable("receipt must be a JSON object")
    status = receipt.get("status")
    if status != "MEASURED":
        return Unavailable("source receipt status is not MEASURED")
    reps = receipt.get("reps")
    if not isinstance(reps, list) or not reps:
        return Unavailable("source receipt has no reps")

    normalized = []
    for index, rep in enumerate(reps, start=1):
        if not isinstance(rep, dict):
            return Unavailable("rep entry %d must be an object" % index)
        missing = [key for key in ("rep", "adapter_dir", "adapter_digest") if key not in rep]
        if missing:
            return Unavailable("rep entry %d missing: %s" % (index, ", ".join(missing)))
        if not isinstance(rep["rep"], int) or isinstance(rep["rep"], bool):
            return Unavailable("rep entry %d has an invalid rep number" % index)
        if not isinstance(rep["adapter_dir"], str) or not rep["adapter_dir"]:
            return Unavailable("rep entry %d has an invalid adapter_dir" % index)
        if not isinstance(rep["adapter_digest"], str) or not rep["adapter_digest"]:
            return Unavailable("rep entry %d has an invalid adapter_digest" % index)
        normalized.append({
            "rep": rep["rep"],
            "adapter_dir": rep["adapter_dir"],
            "adapter_digest": rep["adapter_digest"],
            "claim_status": "REPORTED",
        })

    try:
        source_hash = _hash(receipt)
        evidence = json.dumps({
            "source": "phase_learn receipt",
            "source_sha256": source_hash,
            "source_receipt": receipt,
        }, sort_keys=True)
    except (TypeError, ValueError):
        return Unavailable("receipt is not JSON-serializable")

    value = {
        "ingestion_status": "MEASURED",
        "source_receipt_status": status,
        "source_sha256": source_hash,
        "rep_count": len(normalized),
        "training_claims": "REPORTED",
        "reps": normalized,
    }
    return Measured(value, evidence=evidence)


@willay
def propose_two_rep_run(receipt, resume_supported=False, resume_evidence=""):
    """Return a synthetic propose-only plan; never fire training from this module."""
    if not isinstance(resume_supported, bool):
        return Unavailable("resume_supported must be boolean")
    if resume_supported and not resume_evidence:
        return Unavailable("resume support requires receipted evidence")

    ingestion = ingest_phase_learn_receipt(receipt)
    if isinstance(ingestion, Unavailable):
        return ingestion

    plan = {
        "plan_status": "PROPOSE-ONLY",
        "source_sha256": ingestion.value["source_sha256"],
        "base": "Qwen/Qwen3.5-9B",
        "reps": [1, 2],
        "resume_from_existing_adapters": resume_supported,
        "resume_evidence": resume_evidence or "none",
        "owner_named_yes_required": True,
        "eval_before_promotion": True,
        "live_training_changed": False,
    }
    return Synthetic(
        plan,
        provenance="PROPOSE-ONLY; no fire, merge, promotion, or spend authorized",
    )
