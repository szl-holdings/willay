# Reproduce the Willay checker

The `checker-package` job in [evidence-flow.yml](.github/workflows/evidence-flow.yml)
builds and tests a local wheel on five CPython versions. The existing Python,
Rust and Lean jobs run unchanged. There is no package-index publication, model call or training step.
The protected-main 3.12.16 job retains a wheel and manifest as a review candidate.
The PR job validates the same staging operation without uploading it.

## Build inputs

The matrix pins Python 3.10.22, 3.11.18, 3.12.16, 3.13.18 and 3.14.7.
GitHub's Ubuntu 24.04 image, the pinned setup action and its bootstrap
interpreter and pip form the initial trust boundary. The workflow verifies
the lock file digest before downloading the four pinned binary wheels from
PyPI. The release metadata is available for
[setuptools](https://pypi.org/pypi/setuptools/84.2.1/json),
[wheel](https://pypi.org/pypi/wheel/0.48.0/json),
[pip](https://pypi.org/pypi/pip/26.3/json) and
[packaging](https://pypi.org/pypi/packaging/26.4/json).
Hash checks establish byte identity. Publisher identity still needs
independent verification for release.

For an offline run, stage those four wheels in a clean directory. Set
`WHEELHOUSE` to its absolute path and run from a checkout with LF line
endings. Use the desired Python interpreter and a bootstrap pip with
`--python` support.

```bash
set -euo pipefail
export PIP_CONFIG_FILE=/dev/null
envdir=$(mktemp -d)
python -I -m venv --without-pip "$envdir"
py="$envdir/bin/python"
python -I -m pip --isolated --python "$py" install --disable-pip-version-check \
  --no-index --no-cache-dir --only-binary=:all: --require-hashes \
  --find-links "$WHEELHOUSE" -r build-toolchain.lock
"$py" -I -m pip --isolated check
"$py" -I -B tests/test_checker_toolchain_lock.py
"$py" -I -O -B tests/test_checker_toolchain_lock.py
"$py" -I -B tests/test_checker_distribution.py
"$py" -I -O -B tests/test_checker_distribution.py
```

Each distribution test builds twice in fresh directories using
`SOURCE_DATE_EPOCH=1798416000`. It compares the archive digests, checks
all eight members and their RECORD entries, installs without an index,
then exercises the installed checker in normal and optimized modes outside
the source tree. A valid declaration retaining `Unavailable` and rejected
inputs carry no authority. The tests discard their temporary artifacts.

## Preserve the qualified artifact

To retain a wheel, use the same clean environment and a fresh staging
directory. Compare its digest with the test output on that same platform
and interpreter before consuming it.

```bash
stage=$(mktemp -d)
cp readable_flow.py evidence_flow.py LICENSE NOTICE pyproject.toml CHECKER_PACKAGE.md "$stage/"
SOURCE_DATE_EPOCH=1798416000 "$py" -I -m pip wheel --no-index --no-deps \
  --no-cache-dir --no-build-isolation -w "$envdir/dist" "$stage"
sha256sum "$envdir"/dist/*.whl
```

Compression and platform-specific metadata can change the archive digest.
Pin one exact archive per consumer. If A11oy extracts the two source modules,
also retain their hashes, the upstream revision, LICENSE and NOTICE.
Review any change to these files or the tools and their hashes together.
The candidate artifact is named for the exact packaging checkout SHA. Its
manifest records the checker source SHA, wheel hash, toolchain lock and
normal/optimized test-log digests. The retained wheel must match both tested
archives. It expires after 14 days, so review and retain it before expiration.
The artifact is not a package-index release or a publisher signature.
Static checker qualification grants no permission to publish, sign, deploy
or claim a measurement. See [the local test record](receipts/2026-12-28-checker-package-local.json).
