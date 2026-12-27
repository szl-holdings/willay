# Graph-v2 CPU ancestor-union audit (source-only)

Exact reviewed source base 860442549f260b63323cd35c5ef92ac4b5c05633. Existing frozen v2 corpus and training HOLD are unchanged. This adds a dependency-free independent graph traversal on validated x/a/out only; oracle y is accessed exclusively by metrics to compare outputs. It does not call the learner or predict using learned weights. It does not replace the existing Willay checker, confer authority or claim novel scientific measurement.

On the frozen lock 8dde660e8e26600467ad25d54251358639b723f02f4189d02cc3035b00fdfd64, the deterministic output-ancestor label union matches 160/160 checker outputs, 103 Unavailable positives, zero misses and zero false positives; all four families 40/40. All-declared-source union instead matches 124/160, including dead5 4/40 and 15 Unavailable false positives. All 36 exact-set errors are dead5. A paired counterexample has identical declared Reported/Unavailable labels but leaves Unavailable in an unreachable branch vs connects it to the shown output. Ancestor baseline changes from {Reported} to {Reported, Unavailable}; global union cannot distinguish. Rename/reorder independent source and node declarations preserves exact fingerprints and label output.

## Genuine structural diversity and confounding

Fingerprints omit all serial IDs. Directed graph canonicalization exhaustively permutes invariant color classes (node type, source label optionally, output flag, degrees), takes minimum adjacency bitstring plus color multiplicities, bounded 100000 permutations and no fallback. Full graph includes dead vertices and sharing (not merely unfolded tree). Raw feature types and the boolean label flag are validated before cache lookup; accepted int/float bits normalize only after validation. Counts reflect exact attributed graph isomorphism up to SHA-256 collision and supported search bound. Train has 480 rows but only 4 unlabeled structures / 102 labeled structures; heldout 160 rows only 4 unlabeled / 137 labeled; no structural overlap between splits. Every family has one unlabeled structure. Chain/pair are exclusively two sources (120 each) and fan/diamond_dev exclusively three (120 each), because family selection and serial parity are coupled. Test shared4/reordered4 are exclusively four sources; dead5/wide5 exclusively five. Thus frozen metrics cannot identify isolated effects of source count, depth, topology and dead branches; rows are not independent structural trials.

## Prospective preregistration candidate

prospective_holdout_plan.json defines 54 independently crossed cells, 1080 proposed rows with an independent seed and full failure/overlap policy. It is source-only, not a generated or evaluated dataset. Independently review and freeze generator, canonical structure identities, model/hyperparameters, actual train/dev cohort and plan before generation, then qualify counts and exact symbolic parity without choosing settings from future scores. HOLD if prescribed diversity/feasibility fails. No fallback to previously observed v2 test as final evaluation. Never compare a learned approximation as superior to an exact oracle for this deterministic function.

## Reproduce
    python -I -B experiments/willay_graph_v2/audit_ancestor_union.py
    python -I -B -m unittest discover -s experiments/willay_graph_v2 -p test_ancestor_union.py
    python -I -O -B -m unittest discover -s experiments/willay_graph_v2 -p test_ancestor_union.py

New nine tests and existing seventeen graph tests pass in isolated normal and optimized Python. Hosted CI and learned evaluation NOT RUN. No torch, GPU, external calls, downloads, provider writes or deployment. Existing source/lease guard unchanged. Additive CPU tests only in existing CI.
