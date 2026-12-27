# Offline hierarchical citation lowering (source proposal)

Exact baseline Willay main 720db8e7958c140c39dfafa6d5574fcde006fe08,
existing evidence_flow.py blob b4cb1e0727f8e8aee165c3e090e5a1b53e422037.
No change to the existing checker. The adapter's graph is submitted to check_flow.

The document revision is SHA256 of exact caller-supplied UTF-8 bytes; each span
uses half-open byte offsets, matching revision and SHA256 of the span bytes.
Document IDs are scoped to the caller, not authenticated. Only spans are leaf
declarations; a group is a backwards-only navigation node, not a summary text
or evidence. Summary retrieval can propose a group's ID; group labels cannot
invent support. Each result contains sorted stable source IDs and declared
labels but no raw text. The domain-separated binding schema willay.citation-binding/v1 hashes the UTF-8
ASCII schema prefix plus NUL and canonical JSON containing the checked IR hash,
per-output source-ID sets and sorted selected source declarations (source ID,
leaf ID and declared label). It does not commit unselected source-byte mappings
or document inventory, although all declarations in the label graph are bound
by the IR digest. It is not a signed provenance statement.
Unavailable stays HOLD, all verification/authority flags false; malformed or missing
support is HOLD. Shared paths collapse, duplicate direct edges/outputs/span
identities are rejected. Source IDs are content-derived and not privacy guarantees.

Bounded inputs: 32 documents, 256 KiB each, 1 MiB total; existing checker caps
128 spans, 256 groups, 128 outputs, fan-in 32 and 64 KiB IR. At most 16,384
output source memberships; canonical binding and response capped at 2 MiB. No JSON/API parsing,
indexing, inference, retrieval, provider or claims of factual entailment. Caller
must separately resolve/retain the immutable span declarations and authorize
their use; do not expose these identifiers or hashes publicly without review.

## Research to implementation

- GraphRAG (Edge et al.), https://arxiv.org/abs/2404.16130: entity graphs and
  community summaries help global questions; summaries here only suggest
  navigation IDs, never cite themselves.
- RAPTOR (Sarthi et al.), https://arxiv.org/abs/2401.18059: recursive abstraction
  provides multilevel retrieval; this adapter preserves exact leaf bindings.
- HiRAG (Huang et al.), https://arxiv.org/abs/2503.10150: hierarchical knowledge
  is integrated into indexing/retrieval; here structural provenance only.
- SZL Prisca proposed lineage-aware scoring: https://doi.org/10.5281/zenodo.20499317.
  The source-ID sets are a transparent structural projection, not evidence of
  accuracy, novelty, verified provenance, or implementation of proposed scores.

The existing [extractive-citation control](https://github.com/szl-holdings/szl-retrieval-bench/blob/995a36e6f5b64b74f1bb7ebd889716f274c63b14/docs/extractive-citation-control.md)
checks exact claim substrings, not entailment. This adapter takes no claim text
and does not replace that check. The separate [Prisca proposal router](https://github.com/szl-holdings/retrieval-bench/tree/9b5237bebf67816fcdad05dc845baa4c96291dd9/python/szl_prisca_router)
provides cost-aware proposals, not acceptance or truth. Keep retrieval metrics
and proposal routing separate from evidence admission.

## Test and integrate
Run python -B -m unittest discover -s tests -p test_citation_flow.py and
python -O -B -m unittest discover -s tests -p test_citation_flow.py.
Use existing Willay checker; the draft adds only the two test commands to existing CI. Compare
RAG/GraphRAG/RAPTOR/HiRAG later using same corpus revision, retrieval and generation
budgets, model, held-out query splits and citation correctness, abstention,
latency, cost. No superiority or performance measurements in this prototype.
