# Willay graph message-passing v2 (source only)

This experimental learner consumes validated topology and declared source labels, not
the oracle's predicted labels as input features. Exact Willay remains the oracle.

- Original pinned oracle main: 9961aa0fd49fbdcf36ab2f15fb0a8558bd8de309. The
  checked source hashes remain unchanged at the integration base.
- Fresh locked synthetic corpus: 480 training and 160 test programs; training
  chain/fan/pair/diamond_dev vs four/five-source shared/dead/reordered/wide test
  families. Corpus SHA256:
  8dde660e8e26600467ad25d54251358639b723f02f4189d02cc3035b00fdfd64.
- Declared-label-union baseline: 124/160 exact overall; 0/103 Unavailable misses,
  15 false positives; dead5 4/40 exact. This is not a training result.
- CI runs only isolated CPU corpus, feature separation and mocked admission tests.
  It never imports torch, accesses a GPU, or trains/evaluates a model.
- The bounded learner is a proposal: CUDA-only, 160 updates, 512 MiB allocator
  limit (not whole process), 90 s parent watchdog and 80 s worker alarm.
  The optional checkpoint is local safetensors only when available; no install
  or publication is part of this change.
- Execution is deliberately HOLD. Neither a nonempty caller-provided lease ID
  nor a digest of a caller-supplied resident manifest establishes independent
  scheduler authorization. The CLI and training entry point fail closed before
  GPU discovery or torch import until a real independent scheduler lease verifier
  is implemented and reviewed. There is no override flag.
- Exclusive mode requires no existing GPU compute processes; the optional
  resident mode requires a pinned, bounded and unexpired manifest for the exact
  resident PID/name/used MiB/process start time set, healthy GPU and no unexpected
  process. These are admission diagnostics, not a concurrency lease. Existing
  services must never be interrupted to satisfy a test.
- No live evaluation, training, deployment, provider calls or production
  authority is claimed. Report source, corpus, checkpoint and held-out results
  only after admission and actual execution.
