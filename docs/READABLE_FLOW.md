# Willay readable evidence pages (source-only proposal)

A small original English-like source notation lowers to the existing Willay
evidence-flow/v1 checker. The core graph, not the readable spelling, owns
the semantic checks.

```text
source record is Reported
source missing is Unavailable
link idea from record
join page from idea and missing
show page
```

Save as a local text file and pass it to `python readable_flow.py` on stdin
(e.g. `python readable_flow.py < example.txt` in a shell supporting input
redirection). The single JSON output reports source labels "Reported" and
"Unavailable" for page and contains_unavailable=true. A successful static
check does **not** prove evidence, measure facts or confer authority.
Exit 0 means static checked unqualified; exit 1 means HOLD.
A plain `show` reports structural checking, not readiness: Unavailable remains
visible, with no automatic promotion of declared evidence. Source identifiers
may be sensitive; avoid sharing readback output without its owner's approval.

## Syntax and limits

- ASCII identifiers start with a letter and have up to 64 letters, digits
  or underscores. Keywords and labels are case-sensitive. Source labels
  are exactly Measured, Unavailable, Reported, Synthetic.
- One statement per line; sources first, then links/joins, then shows.
  A link aliases one previous name; a join requires 2–32 distinct previous
  references separated by the literal word "and"; show selects one output.
- Empty lines, surrounding spaces, LF and CRLF are accepted. Internal
  separators are single spaces. No comments, tabs, Unicode glyphs,
  arbitrary expressions, imports, code execution, user-defined effects,
  networking, file-name arguments, or hidden default values.
- Raw input maximum 64 KiB, 1024 lines, 2304 bytes per line. The lowered
  canonical IR must itself fit 64 KiB. Limits are 128 source declarations,
  256 nodes and 128 outputs, with the existing checker as semantic gate.
  Keyboard/shell or file input is caller-owned; no external data access.
- Frontend syntax errors identify a numeric line where applicable, never
  quote a malformed line. Checker semantic errors retain fixed reason
  codes without claiming a specific location.

## Research inspiration, not historical reconstruction

Andean khipu and Maya codices are distinct recordkeeping and cultural
traditions, not interchangeable systems. See Smithsonian [Quipu](https://www.si.edu/collections/snapshot/quipu)
and Library of Congress [Dresden Codex](https://www.loc.gov/item/2021667917/).
Linked records and readable pages are modern software design analogies
only. This notation is not an indigenous language, transliteration,
glyph reconstruction, or historical decipherment.

Shannon's [A Mathematical Theory of Communication](https://doi.org/10.1002/j.1538-7305.1948.tb01338.x)
motivates separating descriptive information statistics from meaning.
Entropy would require an explicitly defined distribution and denominator;
it is deliberately not calculated here and cannot establish factual
truth, evidentiary quality, or trust.

The existing Lean DAG establishes a theorem within its declared
semantic model; this frontend is not yet formally refined to it.
There is no claim of comparative speed, language superiority, production
readiness, external runtime support, or formal parser correctness.

## Validation

`python -B -m unittest discover -s tests -p test_readable_flow.py`
and repeat with `python -O -B`. The synthetic fixtures compare against
the actual checker and invoke the stdin CLI. Existing checker unchanged.
