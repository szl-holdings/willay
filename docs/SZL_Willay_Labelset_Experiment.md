# Willay readable-flow label-set learning — synthetic experiment only

Source basis: [Willay 9961aa0](https://github.com/szl-holdings/willay/tree/9961aa0fd49fbdcf36ab2f15fb0a8558bd8de309). Existing readable_flow/evidence_flow remains the oracle; phase_learn stays a receipt-ingestion/propose-only module. No deployment, language execution, actual provenance validation or theorem claim. This is a small multi-label classifier, not a general-purpose language model or a new theorem.

Train 480 deterministic original programs (chain/fan/pair), hold out 160 structurally disjoint diamond/skip programs. Distinct raw programs, canonical IR digests, normalized graph shapes and source identifiers across splits; all labels from existing checker. Tokenization normalizes identifiers lexically without propagating labels. Train-only majority exact label set and random-weight classifier baselines; exact match and unavailable precision-relevant counts per group and all. The heldout labels never enter training or model selection; fixed step count. Synthetic distribution shift by topology is intentional. No generalization or superiority claim from this experiment. Report raw counts, exact accuracy, unavailable recall/misses/false positives; never use classifier to override checker.

Offline CPU: python -I -B tests/test_labelset_experiment.py (also python -I -O -B); python -B willay_labelset_experiment.py --corpus-only. No PyTorch imported for either.

Only after separate exact source review and explicit authorization on a dedicated offline CUDA runner: use existing torch 2.11.0+cu128 (no install/download), one visible CUDA device, sufficient free VRAM >=1GiB, clean environment, no unrelated services altered. Run `python -B willay_labelset_experiment.py --train-cuda --approve-synthetic-training`. Outer watchdog 90 sec, worker monotonic 60 sec checked across synchronized steps, 120 updates batch32, allocator cap512MiB (not a physical-device hard cap; CUDA context and other nonallocator memory not included); host owner separately enforce hard process/VRAM and network isolation if required. No model weights saved or exported. CLI approval flag is an execution interlock, not identity/authentication. Direct internal worker flags are not an adversarial security boundary. If GPU unavailable or limit reached report HOLD, not success. Source hashes in receipt are local observations, not authenticated provenance. Any successful result is measured locally only, not an independent proof. No network clients, weights download, deployment, or publish paths.

## Existing CI contract

The existing evidence-flow workflow runs only offline CPU corpus/oracle/admission
tests in normal and optimized isolated Python. No torch installation, model
training/inference, provider calls or GPU runner are introduced. The exact
experiment source bytes are unchanged from the first local run.

## Next experiment protocol (not implemented or approved for execution)

The previously observed diamond/skip split is now development evidence, not
an untouched final test. Do not tune against it and then report it as blind.
Before any new training, freeze an original generator and a new heldout
manifest in a separate reviewed change. Include structurally novel topology
groups (unequal-depth branches, multi-input joins, wider fanout/reconvergence,
longer interleaved chains), label permutations and random identifiers.
Use topology-group assignment with canonical structure signatures, and
verify raw, identifier, IR, and canonical structure disjointness across
training, development, final test, and the earlier observed split. Keep
final heldout labels and manifest separate from training code; the custodian
should commit SHA256 of canonical input/label manifest, split rule, seeds,
source/checker version and predetermined metrics before training, but
release labels only to the independent evaluation step. No secret labels
in a public source repository. Isolation must be independently checked.

Candidate: parse input syntax to a finite DAG (only syntactic reference
edges and original declared label tokens), then use learned shared
source/alias/combine transformations and a bounded topological message
passing model with masked variable fan-in; predict four bits at the show
node. No direct symbolic union or oracle-derived labels in the model input.
A fully deterministic checker remains the reference and may always abstain
on invalid syntax. Do not use the learner to assign measured/proved status.
Compare majority, randomly initialized model, original lexical MLP,
learned graph model and symbolic checker using the same frozen corpus.
Pre-fix seeds, parameter/step budget, optimizer, stopping rule,
memory/time caps and metric definitions; report any failure, nondeterminism,
or budget overrun. Tune only on development; exactly one final evaluation
with frozen checkpoints, no repeated tuning on the final heldout. If a
subsequent experiment is requested, use another unseen split.

Report exact bitset match and Unavailable true/retained/missed/false positives
per topology and total, sample count, latency and observed allocator use,
and paired differences versus baselines. Any confidence intervals must
state the synthetic sampling assumptions; do not generalize to real
receipts or arbitrary programs. Nonzero Unavailable misses prevent a
safety/production claim. A learned prediction is never authority: exact
checker output governs; any disagreement or unavailable evidence holds.
Do not deploy, publish, or save model weights as part of this experiment.
