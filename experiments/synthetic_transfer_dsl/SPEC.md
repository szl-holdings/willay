# Synthetic transfer DSL prototype — HOLD for benchmark release

This is a new semantic experiment, not an extension of Willay evidence
provenance, proof, authority, availability or the frozen graph-v2 corpus.
No learner, corpus generator, provider, scheduler or production integration.

## Contract

The parser admits ASCII programs of at most 4096 characters, 4–16 nodes
(4–10 for proposed standard splits; 11–16 proposed size split), up to four
distinct input IDs per node, with unique identifiers and final query.
Newline or semicolon separates declarations. All nodes, including dead
branches, must form a DAG. Forward references are allowed. Each node unions
parents' label sets, with an empty root union, then applies pass, emit[K],
drop[K] or swap[K>L] (rename if K present, else no change). K1…K12 are opaque
synthetic symbols. Self-swap is identity. A queried emit contributes even if
its query path has zero edges. Dead emitters do not contribute.

The independent computation strategies share only the grammar/parsed DAG:
node oracle uses topological bitset evaluation; path oracle enumerates
routes from every emit (including emits with input) carrying one token per
route through downstream drop/swap, ignoring subsequent emit for that
particular token. Terminal tokens union at query. Emit is affine; it preserves
unions of nonempty families but not the empty union. The per-emitter
decomposition accounts for this edge case. The shortcut instead intersects
terminal singleton/empty sets across each emitter's reachable routes then
unions over emitters. On a multitree it equals gold; graphs with divergent
survival or rename at a rejoin may be decisive. Independent algorithm does
not mean independently authored/reviewed implementation; separate review
remains required.

## Fixture finding

The illustrative proposed six-node pair passes the listed aggregate counts:
both 6 edges, 5 query ancestors including itself, longest path 3,
maximum in/out-degree 2, gold K3,K5. The shortcut returns K5 for the rejoin
and K3,K5 for control. But the root count differs (one vs two), the internal
emit/arity differs, and dead-branch degrees differ. Thus this pair is **NOT
admissible** as a matched headline benchmark, despite being a positive unit
test of semantics. No evidence of feasibility of the stronger match yet.

## Scorer

Each call is for one declared system and seed (external ledger must bind both).
The planned ID/program list is authoritative and the scorer independently
recomputes complete observed gold; no partial gold imputation. Predictions
contain id/status/raw and must conserve the exact planned IDs once each.
Missing rows cannot be silently materialized. Explicit not_run rows belong
only to the planned ledger and require raw exactly empty string. IDs are
ASCII alphanumeric initial, then alphanumeric/underscore/dot/colon/hyphen,
1–128 characters. Exact record schemas and at most 10,000 rows per call. Empty string is empty_output; [] is observed
empty. Valid distinct in-vocabulary JSON arrays, in any order, can earn
semantic exact; canonical compact JSON ordered by vocabulary (optional one
trailing LF) earns separate exact string. Fault statuses never earn credit,
even if retained raw happens to parse correctly; operational fault origin
must be externally recorded, not inferred from content. Contradictory
ok/empty_output/parse_error statuses reject. Raw text bounded 8192 characters
and retained in results; malformed ledger raises, never computes a reduced
denominator. Only source program can be model input; gold, shape IDs,
decisiveness and pair metadata are held in the separate scoring manifest,
not provided to a future learner.

## Prospective preregistration, not generated or scored

Freeze generator spec, seed commitment, exact canonical isomorphism algorithm
(including query designation, directed edges, op and label attributes) and
test metadata isolation before any corpus generation. Reserve train/validation
multitree family; query rejoin held out; iso and topo require exact shape
disjointness, all splits require labeled graph disjointness. No serial IDs,
statement order, names or seed-derived metadata as features. Independent
renaming/reordering test and split feature audit. For matched topo/control,
require identical node/edge counts, query ancestor counts, query depth/global
longest depth, root and reachable-root counts, operation×arity×label
multisets, degree distributions including query and reachable/dead partitions,
and answer cardinality; if insufficient feasible matched pairs HOLD, no
padding or relaxed criterion after looking at scores. Match before final
model selection. Log rejected generation attempts by reason. Cap empty
answers at 10% per split and max 10 per shape as proposals; no score reported.

Proposed release gates (all unmeasured): byte-identical 1/16-worker rebuild;
100% two independently reviewed oracle agreement; exact split isolation;
atom divergence ≤0.02 (freeze metric definition separately) and edge-blind
split classifier AUC ≤0.55 on separate validation; shortcut 100% on
multitrees and ≥50% decisive topo; constant/edge-blind/nearest-item exact ≤25%;
fault accounting 100%; a subsequently authorized learned ceiling ≥95% exact.
No threshold adjustment on test after seeing results. Corpus controls and
scorer must qualify before any training; ceiling after separate compute
approval. Planning only: 40k train, 2k validation, up to 2k pairs/split,
feasibility unknown. Primary topology claim proposed only if iid lower CI
≥95%, topology gap upper CI ≤5 points, decisive lower CI ≥90%, missing
≤1%; otherwise report inconclusive/rejection as preregistered. Freeze
clustered bootstrap design and seed variation before measurements.

## Local synthetic tests

From repository root: `python -I -B -m unittest discover -s experiments/synthetic_transfer_dsl -p test_semantic_dsl.py` and
`python -I -O -B -m unittest discover -s experiments/synthetic_transfer_dsl -p test_semantic_dsl.py`. No dependencies beyond
Python standard library. Includes 2,592 small exhaustive-operation fixtures
(two shapes), not a benchmark data split. The existing evidence-flow workflow adds only these two CPU isolated test
commands (normal/-O); no change to graph-v2, lease guard, or current code
contracts. Per-program traversal is bounded by 16 nodes, four incoming
edges per node, and acyclicity; paths may still grow exponentially with node
count. No operation-wide wall-clock deadline is enforced by this API. CI job
retains its existing 15-minute timeout and existing Rust/Lean toolchain steps. Independent review, exact base recheck
and CI effect qualification required before any publication.
