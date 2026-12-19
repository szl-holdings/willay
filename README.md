# WILLAY

**The machine learning language that cannot fabricate.** WILLAY (Quechua: *to inform, to report*) is the SZL estate's ML language: the honesty doctrine enforced by the type system.

## Milestone 1 (this repo, initial)
The honest types + the receipt runtime as a compact Python core:
- **The honest types**: `Measured` (value + evidence), `Unavailable` (reason - the honest abstention), `Reported` (claim, labeled unverified), `Synthetic` (value + provenance, labeled simulated)
- **The fabrication catch**: a `@willay` function returning a bare value raises `WillayError` - fabrication is a type error, demonstrated in the demo
- **The receipt runtime**: every call emits a hash-chained receipt (function, input hashes, outcome hash, prev link, utc); the chain exports to JSON and verifies

## The honest claim (narrowed per the LAP221 B ruling)
WILLAY enforces **abstention and provenance** - a function that cannot produce a value must return `Unavailable`, and every value carries its receipt. It does NOT establish real-world truth: types, signatures, and hashes cannot. The claim is the testable one: **cannot fabricate**, not cannot lie.

## The roadmap
Milestone 2: the Python-transpile subset (WILLAY source -> Python). Milestone 3: the proof layer (the sealed thresholds as compile-time assertions). Milestone 4: the ML semantics (tensors, gradients, training loops as receipted primitives).

Apache-2.0. Doctrine v11. Receipts before claims. See the estate ledger (wave-logs lap221-222) for the charter and the ruling.