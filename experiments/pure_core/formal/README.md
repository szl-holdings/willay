# Willay proof and runtime-invariant review bridge

This is an original review-only bridge, not a theorem about the Python interpreter or production deployment. It uses canonical current sources instead of recreating their claims.

- Lutar Lean at 0629e96e037b1fc2700bbae7a2295942511502c9: `Lutar/Puriq/Formulas/ProvedFormulas.lean` (SHA-256 a9a79ec21074a5e4f8a542a0270050b36ba697654aef8da9cfa1a846ca95413d). F4 backward-edge and F22 sequence proofs are imported, not reimplemented.
- SZL Invariants at 24fb2aa8bb226766d17c3f7a81e709b20e2d5b51: `torch-ext/szl_invariants/__init__.py` (SHA-256 0f7baf63a837a22d48a64001ebba89f8dfdb596437d3a73536564bd5c0645e4f). Run source only; no model/joblib, remote code, signing keys, data or serving.
- SZL Papers at 94e791e769ba41428a72bf2449b899c844e29173: `metadata/locked-claim-contract.json`; historical F4/F22 manuscript review PARTIAL, not a runtime refinement proof.

Pinned Lean 4.35.0, compile the exact Mathlib-free Lutar carrier module within a temporary module root at `Puriq/Formulas/ProvedFormulas.lean`, with the corresponding olean in the same root. Set LEAN_PATH to that root and invoke installed Lean with `-DwarningAsError=true WillayReview.lean`. Check the nine printed axiom sets against standard core axioms; reject sorryAx. The finite model proves completeness/anchor checks, rank-restricted append preservation, acyclicity and position ordering of the encoded sequence.

In this directory run `python -I -B invariant_bridge.py --invariants-parent /path/to/reviewed/torch-ext` and the same with `-O`. Run only the exact immutable source verified by the hash checks. Ten synthetic controls per mode map actual pure-core fixture receipts to an unsigned demo ledger projection. A partial historical hash chain can satisfy the kernel's scoped HOLDS status; completeness, exact prefix/head, receipt projection, and backward references are separate stricter checks. Signature and flywheel-lineage statuses stay UNAVAILABLE. No deployment, signing or training admission. The synthetic gate permits REVIEW_ONLY, never production authority. This is not proof of Python-to-Lean refinement, authenticity, ledger persistence, distributed agreement, or clinical/physical validity. CI integration and independent review are pending.

Sources: https://github.com/szl-holdings/lutar-lean/tree/0629e96e037b1fc2700bbae7a2295942511502c9 ; https://github.com/szl-holdings/szl-invariants/tree/24fb2aa8bb226766d17c3f7a81e709b20e2d5b51 ; https://github.com/szl-holdings/szl-papers/tree/94e791e769ba41428a72bf2449b899c844e29173
