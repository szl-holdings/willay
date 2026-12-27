# Willay evidence pages — offline display prototype

This small static HTML renderer adds a readable local view of a checked
Willay declaration graph. It consumes the existing readable DSL through
`lower_readable`, invokes the actual `check_flow`, and renders only the
accepted canonical IR and checker outputs.

Integration base: Willay main `da71f1d2c0e0f6692441c125707fdcce10da9de4`; the checker and readable frontend remain unchanged. This source-only HTML output is not browser-qualified.

Example (save as an ASCII local file):

```text
source record is Reported
source missing is Unavailable
link idea from record
join page from idea and missing
show page
```

In a shell that supports input redirection, run:

```sh
python readable_page.py < example.txt > page.html
```

Open the resulting HTML file locally. Exit 0 means the same
STATIC_CHECKED_UNQUALIFIED result as the source checker; exit 1 means a
plain HOLD page. A successful page is a structural inspection, not fact
verification, proof, or production readiness.

## Display and data boundaries

- Modern cord-like lines mark an ordered list of records. Actual
  dependency links are labeled, selectable local anchors to earlier
  records. Page-like output cards reproduce the exact declared source
  labels returned by the checker, including explicit "Contains
  Unavailable: yes" text where applicable.
- Meaning does not depend on color. Semantic headings, lists, text
  status, local links, responsive layout, and decorative hidden SVG
  connectors provide a small accessible HTML structure. This is not a
  3D or historically validated representation.
- All three verification/authority fields are false. No scripts, forms,
  images, external resources, public service, retrieval, or code
  execution. Invalid input produces a plain HOLD reason without
  repeating raw input, malformed identifiers, or source text.
- Source is constrained by the existing ASCII and IR bounds, and output
  HTML is capped at 2 MiB. Source identifiers may be sensitive: keep
  generated pages local unless the owner explicitly authorizes sharing.
  Graph information and output identifiers are not anonymized.
- No changes to the existing checker, readback, or citation semantics.

## Inspiration and integration boundaries

Andean khipu and Maya codices are distinct traditions. The
[Smithsonian Quipu](https://www.si.edu/collections/snapshot/quipu)
and [Library of Congress Dresden Codex](https://www.loc.gov/item/2021667917/)
provide historical context, not a template for literal reconstruction.
The visual metaphors here are deliberately neutral modern software
design; no historical glyph, translation, or decipherment is attempted.

The existing SZL [szl-khipu](https://github.com/szl-holdings/szl-khipu)
and [khipu-proof-loom](https://github.com/szl-holdings/khipu-proof-loom)
repositories have separate provenance/arithmetic and proof-oriented
responsibilities. This display does not replace those tools, connect to
their runtime, or claim their mathematical authority. It does not add
entropy as a measure of trust.

## Tests

`python -B -m unittest discover -s tests -p test_readable_page.py`
and repeat with `python -O -B`. Synthetic fixtures parse actual HTML,
check local link targets, output labels, bounds, redacted HOLDs and the
stdin CLI. The HTML is offline source-only: no browser rendering,
screen-reader qualification, deployment or user-facing production claim.
