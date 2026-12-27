# Declaration-only synthetic bridge

The local bridge connects an externally pinned synthetic declaration state to a candidate readable Willay program and a reported static comparison. It is not a live model endpoint, a latent-vector decoder, or an empirical measurement adapter. This public interface does not identify any private source repository, source revision, dataset or deployment.

The canonical Willay lowerer and existing Hatun readback independently recompute declared source-label propagation. An exact match is MATCH_UNQUALIFIED, never scientific truth, proof, authentication, fresh evidence or production admission. An absent TARIPIY comparison is UNAVAILABLE. Missing retained Unavailable labels, wrong program scope, invalid fields, or a mismatched receipt are HOLD.

## Input contract

Pass bounded ASCII JSON on stdin, plus three externally held identity pins:

    python -B nawpaq_simi_taripiy.py --expected-state-sha256 STATE_PIN --expected-nawpaq-revision SOURCE_REVISION --expected-manifest-git-blob MANIFEST_BLOB < synthetic_request.json

Replace the uppercase placeholders with the approved opaque digests. The two source pins are nonzero lowercase 40-hex Git identities; state and receipt digests are lowercase SHA-256. Independently verify these out of band; a digest supplied by the same candidate does not establish provenance or authority.

Root fields are schema (willay.nawpaq-simi-taripiy/v1), state, candidate and taripiy. State schema willay.nawpaq-declared-synthetic-state/v1 has SYNTHETIC_DECLARATIONS_ONLY scope, opaque nonzero 64-hex state_id, exact external source revision and manifest blob, sorted identifier/label inputs, sorted required output identifiers, and state_sha256. Candidate schema willay.simi-readable-candidate/v1 has state_sha256, ASCII readable program, predicted_outputs sorted by output identifier; each output has sorted unique declared source_labels and a consistent contains_unavailable boolean. Input declarations and shown output identifiers must match scoped state declarations; candidate-defined topology is not verification of an independent task goal.

TARIPIY schema willay.taripiy-static-comparison/v1 records SYNTHETIC_STATIC_COMPARISON kind, exact state/candidate/program/IR/readback digests, output_count/exact_count/unavailable_expected/unavailable_misses/unavailable_false_positives counts, verdict, and receipt_sha256. The adapter recomputes every count and compares the entire canonical body. The claimed receipt is not a signed independent observation. Hashing uses compact sorted ASCII canonical JSON and schema domain prefixes where specified in source. See synthetic tests for exact fixture construction.

Limits: 128 KiB request, 32 KiB program, at most 32 declared inputs and 16 outputs plus underlying checker limits. Duplicate keys, extra fields, malformed numbers/labels, mismatched scopes and pins fail closed. Aggregate output contains no raw candidate source or output identifiers. All authenticity, independent measurement, proof and production verification flags remain false.

## Validation

    python -B -m unittest discover -s tests -p test_nawpaq_simi_taripiy.py
    python -O -B -m unittest discover -s tests -p test_nawpaq_simi_taripiy.py

Both commands run in existing evidence-flow CI. Synthetic tests use no model execution, externally sourced records, training, new dependencies, or provider calls. Actual source projection, independent signed evaluation and runtime qualification require separately reviewed contracts and evidence.
