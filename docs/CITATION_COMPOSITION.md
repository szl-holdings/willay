# Citation composition: descriptive information theory only

Source-only module initially tested against Willay main
8516fd5d32e8acc8e16b42750b9373d21cf274f7; reviewed integration base
a64b93fadbe55bb8d2e9320b5c669d44940de0f0 (#11). Both checker blobs unchanged.
Calls existing lower_citations on caller declarations; accepts no arbitrary JSON
readback or metrics supplied by callers. Each output counts distinct selected
source IDs, not paths. Four nonnegative integer bins (Measured, Reported,
Synthetic, Unavailable) sum to the explicit unique-source denominator.
Shannon H = -sum(p log2 p) bits with p=count/denominator and zero bins omitted.
See Claude E. Shannon, A Mathematical Theory of Communication (1948),
https://doi.org/10.1002/j.1538-7305.1948.tb01338.x.
This is a descriptive composition of declared categories, not entropy of
natural language, confidence, claim uncertainty, evidence quality, truth,
proof, ranking, retrieval effectiveness or production authority.

The exact histogram and denominator are authoritative only for this declared
structural input. The float is computed with math.log2 and math.fsum,
rounded to 12 decimal places; compare floats within 1e-12 absolute tolerance
across runtimes. Zero bits can describe all Unavailable and still HOLD.
Equal four-way counts give 2 bits but also HOLD if Unavailable is present.
Invalid/missing support returns HOLD with no numeric reports. A valid
Unavailable declaration remains counted and HOLD, never hidden. All three
verification/authority flags remain false; no source text returned.

Report rows sorted by output ID; labels sorted; versioned SHA256 domain
separator (schema + NUL) and canonical JSON of report without report_sha256
bind this description to the existing selected citation binding digest.
No runtime-independent bit-identical floating guarantee or signer assertion.
Different runtime float implementations can yield different rounded numbers and
therefore different report digests, even when exact histograms agree.
An unchanged caller order and pinned runtime provide deterministic digest;
changing citation graph/order may change binding even if histogram is equal.
Content-derived digests do not provide privacy protection. No data is read
except caller-supplied synthetic/document bytes.

Khipu integration: future read-only display should present exact counts,
denominator, declared labels, status and the descriptive bits as separate fields.
Do not replace Khipu statistics or retrieval metrics, add entropy to ranking,
gate production by entropy, or use this as an accuracy/confabulation score.
No code from any Khipu repository is imported or modified here.

Run python -B -m unittest discover -s tests -p test_citation_composition.py
and python -O -B -m unittest discover -s tests -p test_citation_composition.py.
CI adds only the two composition test commands; no external retrieval,
inference, real data, or deployment.
