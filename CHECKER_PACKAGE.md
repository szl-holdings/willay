# Willay declaration-only checker distribution (offline candidate)

Source-owned narrow distribution for the existing deterministic checker.
It contains only `readable_flow.py` and `evidence_flow.py`, LICENSE,
NOTICE, and
standard wheel metadata. The code files are unchanged. No ML models,
weights, optimizer, runtime/effectors, gateway, receipt signer, or
third-party runtime dependencies are included.

Checker source revision:
`560dc7538e4b11e4f27b1ec071fb36db28cc6628` (not the future packaging commit).
Exact SHA-256:
- readable_flow.py: `6a3126af2fd8f59229a7a843ea4f96970002a21be40932bac0aab2eb5659f31f`
- evidence_flow.py: `e98c40729c575317cbd4a04c68e15bf6e7646d068bb5a042a4e8b3eef7cec16c`

Apache-2.0. Local-version candidate, **not published to PyPI**. Build using
the pinned toolchain and fixed build epoch in CHECKER_PACKAGE_CI.md.
Use an isolated install target/venv and pin wheel bytes plus the code-file
digests in the consuming build. Module names remain the existing top-level
names to preserve script imports; consumer must prove no collision and exact
installed origins from the same reviewed artifact before use. No dynamic
imports based on requests or alternative checkout paths. Source revision and
hashes identify these reviewed bytes, not an authentic publisher signature.

Existing API: `readable_flow.check_readable(raw_bytes)` calls the existing
`evidence_flow.check_flow`. The result is static labels only. Invalid input
returns HOLD; valid input returns STATIC_CHECKED_UNQUALIFIED, including any
Unavailable label. Every measurement/proof/production_authority flag remains
false; no durable archived receipt is emitted by this package. A consuming
A11oy check-only endpoint must keep those semantics, return UNAVAILABLE if
the exact package/binding is missing, and never call an agent, model,
gateway signer or runtime tool.

Local test:
`python -B -m unittest discover -s tests -p test_checker_distribution.py`
and with `-O`. Test inspects only built wheel contents and isolated imports;
does not deploy, publish, or run any model. No public package index upload.
Production use remains HOLD until source-owner review, exact artifact
binding and consumer isolation/CI effect qualification.
