# Python-shaped Willay pure-core experiment (review only)

The long-term product vision is a practical language for ordinary applications and
scientific ML, with provenance and uncertainty represented explicitly rather than
an optional log. This is a small executable experiment, not the public
declaration-only package, not a replacement for the legacy trusted-source
transpiler, and not a production runtime. No claims of factual truth or theorem
refinement. Existing Willay, Quartet and Khipu authority boundaries stay unchanged.

## Example

```python
def total(quantity, price):
    subtotal = quantity * price
    if subtotal > 100:
        return subtotal - 10
    return subtotal
```

Host fixture supplies exact rational evidence-declared values. The program
returns exact 110 for quantity 3 and price 40; labels track both data and
conservatively tracked control dependencies. Labels are declared provenance,
not verified evidence. No measurement, proof, signing, I/O or execution
authority is inferred. Unknown/missing input, invalid arithmetic and exhausted
fuel produce Unavailable, not a fabricated number. Assignments fail closed on
unavailable expressions (even unused ones); exceptional exits retain observed
operand/control labels. The receipt binds the requested fuel limit separately
from actual steps. Host entry accepts at most eight values.

## Scope

Python-shaped syntax parsed by ast only; never exec/eval or compile arbitrary
host code. Closed ASCII grammar of function definitions, exact bounded rational
and boolean constants, local assignment, arithmetic/comparison, if/return and
calls to declared functions. No imports, attributes, strings, modules, mutable
containers, loops, comprehensions, filesystem, network, external calls, model
calls, or runtime tool execution. Fuel, depth, AST size, integers and source
length bounded. Conservative implicit control labels are included. Host-level
impure-object attacks or OS sandbox isolation are outside scope. Recursion is
bounded, not general Turing-complete execution. A deterministic fixture receipt
binds input/program identity and reported result; not a signature.

Actual existing Willay checker is cross-checked over selected output-label
declarations in tests; observational agreement is not formal executable
refinement, independently authenticated provenance, or general mathematical
proof. The pure interpreter is not included in the published checker wheel.

## Next stages (HOLD until reviewed)

1. Specify the complete grammar and type/effect rules; independent reference
   interpreter/spec agreement. Formalize control-flow label propagation and
   compile-time treatment of unavailable values.
2. Add safe bounded collections, modules, loops and generics, stable errors,
   package tooling, debugger/test harness and language server.
3. Design reviewed explicit I/O effect capabilities and runtime admission,
   using independent checked Khipu receipts and real source identities. Do not
   treat a caller-supplied Measured label as actual measurement.
4. Prove restricted lowering/refinement between source, typed IR, interpreter
   and Rust/Python backends; separate oracle, proof, and authorization.
5. Benchmark independently against Python and restricted baselines; only
   publish an artifact after code/rights/CI/reproducibility and owner release.

## Run

python -I -B -m unittest discover -s experiments/pure_core -p test_pure_core.py
python -I -O -B -m unittest discover -s experiments/pure_core -p test_pure_core.py

These are original CPU-only synthetic tests, no third-party runtime dependencies,
model, training, publication or production admission.


## Finite mathematical reference (review only)

The original integer cross-product oracle in reference_oracle.py evaluates a
bounded grid of rational operand pairs independently from the interpreter's
Fraction arithmetic, plus nested conditional cases and explicit missing/type
controls. Each execution checks the result, declared labels, receipt digest and
fuel/authority bounds. A deliberately incorrect value with a recomputed
digest must be rejected by the comparison. The reference checks 6,699 cases
per execution mode; it is not an independent reviewer, proof of general
semantics, parser correctness, or a verified compiler.

Design references (not reused code or endorsement):
- https://compcert.org/man/manual001.html ? specifications and semantic preservation.
- https://compcert.org/man/manual004.html ? reference interpretation and observable outcomes.
- https://lean-lang.org/functional_programming_in_lean/Introduction/ ? pure typed computation.
