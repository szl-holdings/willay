# Willay evidence-flow frontier: Rattle, Blood and the SZL Quartet

Status: PROPOSE-ONLY research rung, not verified compilation or production admission.
Study date: 2026-12-27. Willay baseline f9e2eb4ddfee7a98f5d7ae4d1eea64c913479326.
The existing dirty ML/legacy transpiler PR #1 is not superseded by this additive rung.

## Upstream primary sources and design decisions

- [Rattle (Apache-2.0; check per-folder notices)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56):
  contracts over a typed intermediate representation and semantics-preserving
  backend proofs. The frontend is trusted; machine-model assumptions and foreign
  code limit guarantees. It is an unaudited research preview, not a production
  dependency. Read the [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md),
  [expression compiler example](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/exprc),
  [AnTT](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt),
  [full related-work index](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/RELATED_WORK.md)
  and [AnTT sources](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/sources.md).
  Adapt: independently specified finite semantics, separately checked proof
  obligations, explicit trust boundaries, no claim that checked IR equals executable.
- [Blood (MIT; inspect individual notices)](https://github.com/anomalyco/blood/tree/9d0f226345ff08ab13c41bd0352e5d9657d1cf15):
  explicit capabilities and failures, ownership summaries, reusable definition
  checks, generated-input tests and finite-state checks. Known ownership gaps
  and unaudited libraries exclude it as a production dependency. Read the
  [language guide](https://github.com/anomalyco/blood/blob/9d0f226345ff08ab13c41bd0352e5d9657d1cf15/docs/guide/language.md),
  [ownership specification](https://github.com/anomalyco/blood/blob/9d0f226345ff08ab13c41bd0352e5d9657d1cf15/docs/features/ownership-spec.md),
  [security policy](https://github.com/anomalyco/blood/security), and
  [benchmark suite](https://github.com/anomalyco/blood-benchmarks/tree/0e90979cd3e180ba52350dc0aea21c9154237f90).
  The benchmark index distinguishes measured from pending results and discloses
  comparison settings; use the methodology, not claimed speedups.
  Adapt: explicit empty effect set for a pure first rung, content identities,
  fixture parity and later incremental rechecks with cold-build equivalence.

Focused bibliography (research index, not a claim of exhaustive review of every
publication): [Leroy, verified compiler (2009)](https://doi.org/10.1145/1538788.1538814);
[Cuellar et al., Concurrent Permission Machine / Concurrent CompCert](https://www.cs.princeton.edu/research/techreps/1071);
[Cho et al., sequential reasoning under weak memory (2022)](https://doi.org/10.1145/3519939.3523718);
[Jung et al., RustBelt (2018)](https://plv.mpi-sws.org/rustbelt/popl18/);
[Xia et al., Interaction Trees (2020)](https://popl20.sigplan.org/details/POPL-2020-Research-Papers/14/Interaction-Trees-Representing-Recursive-and-Impure-Programs-in-Coq);
[Mokhov et al., Build Systems a la Carte (2018)](https://www.microsoft.com/en-us/research/publication/build-systems-la-carte/).
Use their semantic preservation, explicit effect models, ownership proof scope
and dependency-recheck principles. No upstream code imported or external
toolchain installed from Rattle or Blood. No endorsement implied.

## Existing Willay boundary and direction

The original Python decorators check outcome classes at runtime; the transpiler
passes trusted Python bodies through and executes them. A hash chain is not
truth, and the existing hardcoded sensor demonstration is not verified sensor
evidence. The threshold-checking decorator is not a proof kernel. These
limitations motivate a separate bounded IR instead of broadening claims.

This rung accepts a closed JSON document, validates ordered DAG references, and
records **declared** provenance label sets. It accepts neither values, evidence
claims, arbitrary source, external effects, nor a user-supplied output label.
Each input is a singleton set. Alias preserves its set; combine is union of
the referenced sets. In particular, an unavailable source is not dropped and
a measured declaration cannot be introduced by an operation. Even if every
input declares Measured, **measurement_verified remains false**. No runtime
integration, real measurement, policy authority, or proof of parser correctness.

The source label set is intentionally not a linear trust ranking: Reported and
Synthetic are different kinds, and a mixed set must remain mixed. Canonical
JSON is a restricted local encoding (only the schema's strings, arrays, and
objects), not a claim of general RFC 8785 conformance. Digest binds normalized
structural input, not external artifact bytes or signer authorization.

## Quartet implementation and next gates

1. **Python:** evidence_flow.py validates duplicate-free bounded JSON, identifier
   syntax, topological order, explicit empty effects, canonical structure and
   provenance propagation; result STATIC_CHECKED_UNQUALIFIED.
2. **Rust:** rust/evidence_flow.rs independently represents the four labels
   as bits. Tests cover all 16 pairs and 64 triples; Python-to-Rust table
   differential checks all 16 joins. This is not a compiler or a proof of Rust
   machine-code semantics.
3. **Lean 4:** lean/EvidenceFlow.lean proves the abstract tree's carried
   membership equals membership among leaves, no new measured label appears
   without a measured input, and unavailable membership is retained. The
   kernel reports only propext, no sorryAx. The tree model is not yet a
   refinement theorem for Python parsing, DAG lowering, Rust, or serialization.
4. **COFFEE:** future adapter binds a versioned canonical material-spec IR,
   contract ID, exact source and certificate digest as external declared
   evidence. It must not promote simulation into physical measurement.
   Do not change COFFEE's existing material semantics or duplicate its checker.

Follow-up work in order: formalize DAG-to-tree refinement and canonical identity
in Lean; independently parse the same full IR in Rust and compare generated
well-formed/ill-formed documents; create typed arithmetic with explicit range
and error semantics; define effect capabilities with injected deterministic
test providers and no implicit effects; bind verified signer policy and exact
source/artifact/evaluation IDs through existing SZL receipt and lineage
libraries; add incremental cache equivalence and isolated cold rebuild;
integrate trusted legacy adapters only after review. Model outputs are
proposals, not proof witnesses until independently checked. No runtime model
execution or deployment in this phase.

## Evaluation protocol

For each stage predeclare the exact test manifest, repository and toolchain
revision, contract IDs, seeds, and resource bounds. Include empty,
mixed-provenance, malformed, duplicate, forward-reference, boundary and
unavailable cases. Separate semantic coverage from wall-clock timings. Measure
cold and warm runs on matched hardware and versions, repetitions and variance;
include failures and unavailable results, use paired baselines, report
no-advantage honestly. Never compare preliminary upstream marketing figures
to a different workload. No comparative performance or novelty result yet.

Local bounded synthetic source checks on Desktop Commander:
12 Python tests normal and optimized; 16 pair subcases; 2 Rust tests (all
pairs/triples); 16/16 Rust/Python table joins; Lean 4.35.0 accepts the three
abstract theorems and prints propext for each. These checks do not establish
production readiness or independent validation of the compiler.
