#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

# A standard public runner only. This is not permission to run if visibility
# later changes: the owner must disable this workflow before conversion.
test "${GITHUB_ACTIONS:-}" = true
test "$(uname -m)" = x86_64
python3 -B - <<'PY'
import json, os
with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
    event = json.load(f)
if event.get("repository", {}).get("private") is not False:
    raise SystemExit("HOLD: expected public repository")
PY

preflight() {
  local path="$1" disk_mib="$2" mem_mib="$3"
  df -Pk "$path"
  test "$(df -Pk "$path" | awk 'NR==2 {print $4}')" -ge "$((disk_mib * 1024))"
  test "$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)" -ge "$((mem_mib * 1024))"
}
pull_image() {
  local image="$1" disk_mib="$2" mem_mib="$3"
  command -v docker
  local docker_root
  docker_root="$(docker info --format '{{.DockerRootDir}}')"
  preflight "$docker_root" "$disk_mib" "$mem_mib"
  docker pull --platform linux/amd64 "$image"
  test "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image")" = linux/amd64
  docker image inspect --format 'Pinned image ID: {{.Id}}' "$image"
}

case "${1:?qualification plane required}" in
  rocq)
    image='rocq/rocq-prover@sha256:7040d7895affeebbfcce685391f0117d9be590f732410da7fd750b7739e2eb96'
    sha256sum proofs/rocq/WillayEvidenceFlow.v
    pull_image "$image" 6144 4096
    docker run --rm --pull=never --platform linux/amd64 --network none \
      --cap-drop ALL --security-opt no-new-privileges --pids-limit 256 \
      --memory 3g --cpus 2 \
      --mount "type=bind,src=$root/proofs/rocq,dst=/proof-source,readonly" \
      --entrypoint /bin/bash "$image" -lc '
      set -euo pipefail
      test "$(id -u)" -ne 0
      export LC_ALL=C
      work="$(mktemp -d)"
      cp /proof-source/WillayEvidenceFlow.v "$work"
      cd "$work"
      opam exec -- rocq --version | tee version.log
      grep -Eq "version 9\.3\.1([^0-9.]|$)" version.log
      opam list --installed --columns=name,version --color=never | tee packages.log
      grep -Eq "^rocq-stdlib[[:space:]]+9\.2\.0[[:space:]]*$" packages.log
      sha256sum WillayEvidenceFlow.v
      opam exec -- rocq compile -Q . Willay WillayEvidenceFlow.v 2>&1 | tee compile.log
      test -s WillayEvidenceFlow.vo
      test "$(grep -Fxc "Closed under the global context" compile.log)" -eq 4
      tr "\n" " " < compile.log | grep -Eq "check_guarded: true[[:space:]]+check_positive: true[[:space:]]+check_universes: true[[:space:]]+definitional uip: false"
      opam exec -- rocq check -Q . Willay -silent -o Willay.WillayEvidenceFlow
      sha256sum WillayEvidenceFlow.vo
    '
    ;;
  isabelle)
    image='makarius/isabelle@sha256:1391fd09d21c64073707bb2ed372c48b9d9b5f04c073e8620d7d565d10866fd1'
    sha256sum proofs/isabelle/ROOT proofs/isabelle/*.thy
    # The proof theory contains only datatype/fun/definition/theorem declarations.
    # No added axiomatization, arbitrary ML, oracle, proof-skip or other imports.
    if grep -Eq '\b(axiomatization|axioms|oracle|sorry|oops|ML|ML_file|condition|condition_proofs|quick_and_dirty)\b|\\<proof>' proofs/isabelle/WillayEvidenceFlow.thy; then
      echo "HOLD: prohibited Isabelle proof-source construct" >&2
      exit 1
    else
      test "$?" -eq 1
    fi
    test "$(grep -Ec '^[[:space:]]*imports Main[[:space:]]*$' proofs/isabelle/WillayEvidenceFlow.thy)" -eq 1
    pull_image "$image" 10240 8192
    docker run --rm --pull=never --platform linux/amd64 --network none \
      --cap-drop ALL --security-opt no-new-privileges --pids-limit 512 \
      --memory 8g --cpus 2 \
      --mount "type=bind,src=$root/proofs/isabelle,dst=/proof-source,readonly" \
      --entrypoint /bin/bash "$image" -lc '
      set -euo pipefail
      test "$(id -u)" -ne 0
      export LC_ALL=C
      work="$(mktemp -d)"
      cp /proof-source/ROOT /proof-source/*.thy "$work"
      cd "$work"
      i=/home/isabelle/Isabelle/bin/isabelle
      test -x "$i"
      "$i" version | tee version.log
      grep -Eq "^Isabelle2026([[:space:]]|$)" version.log
      "$i" build -j1 -d . Willay_Evidence_Flow
      "$i" build_log -v Willay_Evidence_Flow | tee proof.log
      grep -Fq "WILLAY_ISABELLE_ORACLES_EMPTY" proof.log
      sha256sum ROOT *.thy proof.log
    '
    ;;
  mathlib)
    preflight "$RUNNER_TEMP" 8192 6144
    command -v sudo
    command -v unshare
    command -v runuser
    # Cold, isolated checkout. Only source/dependency preparation has network.
    work="$(mktemp -d "$RUNNER_TEMP/willay-mathlib.XXXXXXXX")"
    cp -R proofs/mathlib "$work/project"
    cd "$work"
    archive=lean-4.35.0-linux.tar.zst
    curl --fail --silent --show-error --location --proto '=https' --retry 2 \
      --connect-timeout 15 --max-time 600 --output "$archive" \
      "https://github.com/leanprover/lean4/releases/download/v4.35.0/$archive"
    echo "7289597a44543246c9227b8cae501767e095ce17f6d448b95fc4a8dc97268f6d  $archive" | sha256sum --check
    tar --zstd -xf "$archive"
    bin="$work/lean-4.35.0-linux/bin"
    test -x "$bin/lean"
    test -x "$bin/lake"
    test -x "$bin/leantar"
    export PATH="$bin:/usr/bin:/bin"
    lean --version | tee lean-version.log
    grep -Eq "version 4\.35\.0([^0-9.]|$)" lean-version.log
    mkdir "$work/home" "$work/mathlib-cache"
    export HOME="$work/home"
    export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
    export MATHLIB_CACHE_DIR="$work/mathlib-cache"
    unset MATHLIB_CACHE_GET_URL MATHLIB_CACHE_DEBUG_USE_LEGACY
    cd "$work/project"
    python3 -B verify_pins.py fetch
    # The pinned publisher cache supports module-specific downloads and an
    # explicit master-only read namespace. No forks or uploads, no CI cache.
    lake exe cache get --repo=leanprover-community/mathlib4 --cache-from=master Mathlib.Data.Finset.Lattice.Basic
    python3 -B verify_pins.py check
    test -s .lake/packages/mathlib/.lake/build/lib/lean/Mathlib/Data/Finset/Lattice/Basic.olean
    sha256sum EvidenceSet.lean lake-manifest.json lean-toolchain lakefile.toml
    # Run as the original unprivileged runner user in a fresh network namespace.
    # A missing isolation capability is a failure, never an online fallback.
    runner_user="$(id -un)"
    sudo -n unshare --net -- /usr/sbin/runuser -u "$runner_user" -- \
      /usr/bin/env -i PATH="$PATH" HOME="$HOME" LC_ALL=C \
      GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 \
      lake env lean -o EvidenceSet.olean EvidenceSet.lean 2>&1 | tee proof.log
    test -s EvidenceSet.olean
    python3 -B verify_pins.py audit proof.log
    python3 -B verify_pins.py check
    sha256sum EvidenceSet.olean proof.log
    ;;
  *)
    echo "Unknown qualification plane" >&2
    exit 2
    ;;
esac
