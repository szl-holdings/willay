# Willay to Hatun — local declaration readback proposal v1

**Status: source-only local adapter; no MCP tool registration, HTTP endpoint, signer, provider, model execution, Lean verification, or production authority.** Exact Willay base `e0b7eafc79ea49b4248a795de87f46fcb4bafaef`, existing pure `evidence_flow.py` blob `b4cb1e0727f8e8aee165c3e090e5a1b53e422037` unchanged. Legacy runtime untouched.

References: [MCP tools structured output specification (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) describes structuredContent and outputSchema validation. [Hatun formula-call binding](https://github.com/szl-holdings/hatun-mcp/blob/8153a6aac9ea0dd758e54d1cbe04b5b9615055cd/docs/FORMULA_RECEIPT_BINDING.md) is a separate signed formula-specific contract. This proposal uses the idea of request/result binding and local comparison, does not copy signer logic, does not extend Hatun's server or receipt schema, and does not imply a signature or MCP compliance.

## Offline interface
Only use synthetic or explicitly approved non-sensitive graphs. Output IDs and declared labels can be sensitive; do not send this envelope to an external service or log it without an independently reviewed data boundary.

```sh
python hatun_flow_readback.py emit < synthetic-ir.json > readback.json
python hatun_flow_readback.py verify --input synthetic-ir.json --response readback.json
```

Emit accepts at most 64 KiB raw stdin bytes (reads cap+1), checks with the actual existing pure checker. Verify accepts explicit local regular files, each read once bounded; no external network/process execution, no file writes by adapter, no real graphs required. The producer stdout JSON object is a candidate for future structuredContent, not a JSON-RPC message. The verify stdout is a compact independent comparison without raw graph identifiers. Both return exit 0 only for a structurally checked matching graph; validly reproduced graph HOLD and unadmitted/mismatched responses exit 1. Bounded malformed graph may yield a bound HOLD envelope; oversize is unbound HOLD without partial hash. It is never a PASS decision.

## Typed versioned envelope
Exactly these fields:
- schema string `willay.hatun-evidence-readback/v1`; canonicalization string `python-json-ascii-sorted-compact-v1`.
- input object exactly `raw_size` (integer 0..65536, not bool) and `raw_sha256` (64 lowercase hex characters over exact original bytes). Whitespace/reordered keys change raw identity even if canonical graph hash matches.
- flow_result is exact output of existing `check_flow(raw)`: status `STATIC_CHECKED_UNQUALIFIED` or `HOLD`, reason string/null, `ir_sha256` canonical graph digest/null on HOLD, outputs list with declared IDs, sorted source labels and contains_unavailable boolean, all original verification/authority flags false. The word Measured is a provenance **declaration**, not an actual measurement or verified evidence. Unavailable is preserved.
- verification object exact booleans all false: measurement_verified, proof_verified, signature_verified, identity_verified, freshness_verified, production_authority.
- readback_sha256 hash of ASCII schema + NUL + ASCII body + NUL + canonical body bytes (all fields other than readback_sha256). Canonical body is Python json.dumps sort_keys=True, compact separators, ensure_ascii=True, allow_nan=False, ASCII. Not RFC 8785/JCS. Original checker IR SHA is distinct from exact raw SHA and envelope hash.

Response max64 KiB, container depth16; reject duplicate decoded JSON keys, malformed UTF8, floats/nonfinite, integer outside bounded size, extra/missing fields, wrong nested types and list order. Verification independently recomputes exact expected envelope on saved raw input and compares canonical bytes (not bool/int-coercing Python equality). Even rehashing a forged response cannot pass local recomputation. Exact response whitespace not bound; canonical body is bound. Hashes are self-correspondence only, not signature/authenticity, freshness, clock, source rights, durable replay protection or production authorization.

Future Hatun integration needs independently authorized schema, authenticated caller/service and tool-specific scope, separately reviewed publication/privacy boundary, typed structuredContent and outputSchema validation, binding to authenticated response, pending-request freshness and atomic consumption if needed. Do not register a tool or claim a live endpoint on the basis of this proposal. No external providers or Lean/model execution in tests.

## Local validation
```sh
python -B -m unittest discover -s tests -p test_evidence_flow.py
python -O -B -m unittest discover -s tests -p test_evidence_flow.py
python -B -m unittest discover -s tests -p test_hatun_flow_readback.py
python -O -B -m unittest discover -s tests -p test_hatun_flow_readback.py
```
Existing CI adds these two adapter test commands to existing evidence-flow workflow; no runtime exposure, deployment/tag/release workflow change. Hosted CI not run unless separately reviewed draft source is opened. No proof claims.
