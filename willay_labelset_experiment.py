"""Tiny synthetic Willay readable-flow label-set learning experiment.

No external inputs, model weights, network, publication, or authority.
The checker, not the learner, defines the expected label-set.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time

from readable_flow import check_readable, lower_readable

SOURCE = "9961aa0fd49fbdcf36ab2f15fb0a8558bd8de309"
LABELS = ("Measured", "Reported", "Synthetic", "Unavailable")
GROUPS = {"train": ("chain", "fan", "pair"), "heldout": ("diamond", "skip")}
SEEDS = {"train": 104729, "heldout": 130363}
TRAIN_N, TEST_N, STEPS, BATCH = 480, 160, 120, 32
MODEL_SEED = 20261227
MAX_TOKENS = 96
MAX_VRAM = 512 * 1024**2
MIN_FREE_VRAM = 1024 * 1024**2
MAX_SECONDS = 60
WATCHDOG_SECONDS = 90
WORDS = ("<pad>", "source", "is", "link", "from", "join", "and", "show", "\n") + LABELS + tuple("id"+str(i) for i in range(12))
TOKENS = {word: i for i, word in enumerate(WORDS)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def build_corpus(split):
    """Original paired synthetic topology examples; no external data."""
    if split not in GROUPS:
        raise ValueError("invalid split")
    rng = random.Random(SEEDS[split])
    n = TRAIN_N if split == "train" else TEST_N
    rows = []
    for i in range(n):
        group = GROUPS[split][i % len(GROUPS[split])]
        names = [f"{split}{i}x{rng.randrange(10**9):09d}_{j}" for j in range(7)]
        a, b, c, d, e, f, g = names
        labs = [rng.choice(LABELS) for _ in range(3)]
        lines = [f"source {name} is {lab}" for name, lab in zip((a,b,c),labs)]
        if group == "chain":
            lines += [f"link {d} from {a}", f"link {e} from {d}", f"show {e}"]
        elif group == "fan":
            lines += [f"join {d} from {a} and {b} and {c}", f"show {d}"]
        elif group == "pair":
            lines += [f"join {d} from {a} and {b}", f"link {e} from {d}", f"show {e}"]
        elif group == "diamond":
            lines += [f"join {d} from {a} and {b}", f"join {e} from {a} and {c}", f"join {f} from {d} and {e}", f"show {f}"]
        else:
            lines += [f"link {d} from {a}", f"join {e} from {d} and {b}", f"join {f} from {e} and {c}", f"show {f}"]
        raw = ("\n".join(lines)+"\n").encode("ascii")
        result = check_readable(raw)
        if (result["status"] != "STATIC_CHECKED_UNQUALIFIED" or len(result["outputs"]) != 1 or
                any(result[k] is not False for k in ("measurement_verified", "proof_verified", "production_authority"))):
            raise ValueError("oracle refused synthetic program")
        out = result["outputs"][0]
        label = [int(x in out["source_labels"]) for x in LABELS]
        if bool(label[-1]) != out["contains_unavailable"]:
            raise ValueError("inconsistent oracle")
        ir = json.loads(lower_readable(raw))
        index = {v["id"]: j for j,v in enumerate(ir["inputs"]+ir["nodes"])}
        sig = tuple((v["op"], tuple(index[x] for x in v["refs"])) for v in ir["nodes"]) + (("show", tuple(index[x] for x in ir["outputs"])),)
        rows.append({"program": raw.decode("ascii"), "group": group, "ids": sorted(index), "structure": sig, "ir_sha256": result["ir_sha256"], "target": label})
    return rows


def encode(program):
    """Lexical normalization of identifiers by first appearance, not label propagation."""
    seen, tokens = {}, []
    for line in program.splitlines():
        for word in line.split():
            if word not in TOKENS or word.startswith("id"):
                word = seen.setdefault(word, "id"+str(len(seen)))
            tokens.append(TOKENS[word])
        tokens.append(TOKENS["\n"])
    if len(tokens) > MAX_TOKENS:
        raise ValueError("token budget")
    return tokens + [0]*(MAX_TOKENS-len(tokens))


def prepare():
    train, heldout = build_corpus("train"), build_corpus("heldout")
    for key in ("program", "ir_sha256", "structure"):
        if {row[key] for row in train} & {row[key] for row in heldout}:
            raise ValueError("split overlap: "+key)
    if {x for r in train for x in r["ids"]} & {x for r in heldout for x in r["ids"]}:
        raise ValueError("identifier overlap")
    for row in train+heldout:
        encode(row["program"])
    return train, heldout


def score(rows, predictions):
    if len(rows) != len(predictions) or not rows:
        raise ValueError("prediction cardinality")
    groups = {}
    for row,pred in zip(rows,predictions):
        if type(pred) is not list or len(pred) != 4 or any(type(x) is not int or x not in (0,1) for x in pred):
            raise ValueError("prediction bitset")
        for group in ("all", row["group"]):
            v = groups.setdefault(group, dict(n=0, exact=0, unavailable_true=0, unavailable_retained=0, unavailable_missed=0, unavailable_false_positive=0))
            target = row["target"]
            v["n"] += 1
            v["exact"] += int(pred == target)
            v["unavailable_true"] += target[-1]
            v["unavailable_retained"] += int(target[-1] == 1 and pred[-1] == 1)
            v["unavailable_missed"] += int(target[-1] == 1 and pred[-1] == 0)
            v["unavailable_false_positive"] += int(target[-1] == 0 and pred[-1] == 1)
    for v in groups.values():
        v["exact_accuracy"] = v["exact"]/v["n"]
        v["unavailable_recall"] = v["unavailable_retained"]/v["unavailable_true"] if v["unavailable_true"] else None
    return groups


def majority(train, heldout):
    counts = collections.Counter(tuple(row["target"]) for row in train)
    mode = min(counts, key=lambda key: (-counts[key],key))
    return score(heldout, [list(mode) for _ in heldout])


def check_admission(approved, device, total, free):
    if approved is not True or device != "cuda:0":
        raise ValueError("explicit CUDA training admission required")
    if type(total) is not int or type(free) is not int or total < MIN_FREE_VRAM or free < MIN_FREE_VRAM or free > total:
        raise ValueError("insufficient or invalid free VRAM")
    return MAX_VRAM/total


def corpus_report(train, heldout):
    root=Path(__file__).resolve().parent
    return {"schema":"szl.willay-labelset-experiment/v1", "source_basis":SOURCE,
            "source_remote_verified":False,
            "experiment_sha256":digest(Path(__file__).read_bytes()),
            "checker_source_sha256":{name:digest((root/name).read_bytes()) for name in ("readable_flow.py","evidence_flow.py")},
            "train_sha256":digest(canonical(train)), "heldout_sha256":digest(canonical(heldout)),
            "seeds":dict(SEEDS,model=MODEL_SEED), "train_n":len(train), "heldout_n":len(heldout),
            "train_groups":dict(collections.Counter(r["group"] for r in train)),
            "heldout_groups":dict(collections.Counter(r["group"] for r in heldout)),
            "majority":majority(train,heldout), "production_authority":False,
            "measurement_verified":False,"proof_verified":False}


def train_cuda():
    # Only the separately authorized worker imports torch. No model files or
    # remote datasets. CUDA allocator limit is not a whole-process VRAM cap.
    import torch
    from torch import nn
    start=time.monotonic()
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:
        raise ValueError("exactly one visible CUDA device required")
    device="cuda:0"
    free,total=torch.cuda.mem_get_info(0)
    fraction=check_admission(True,device,total,free)
    torch.cuda.set_per_process_memory_fraction(fraction,0)
    torch.manual_seed(MODEL_SEED)
    torch.cuda.manual_seed_all(MODEL_SEED)
    torch.use_deterministic_algorithms(True)
    train,heldout=prepare()
    def arrays(rows):
        return (torch.tensor([encode(r["program"]) for r in rows],dtype=torch.long,device=device),
                torch.tensor([r["target"] for r in rows],dtype=torch.float32,device=device))
    x,y=arrays(train)
    # The test labels never enter train or optimizer. Evaluate only baseline
    # and the final fixed-step model; do not choose a model using test scores.
    hx=torch.tensor([encode(r["program"]) for r in heldout],dtype=torch.long,device=device)
    model=nn.Sequential(nn.Embedding(len(WORDS),16),nn.Flatten(),nn.Linear(MAX_TOKENS*16,64),nn.ReLU(),nn.Linear(64,4)).to(device)
    def evaluate():
        model.eval()
        with torch.no_grad():
            predictions=(model(hx)>=0).to(torch.int64).cpu().tolist()
        return score(heldout,predictions)
    untrained=evaluate()
    optimizer=torch.optim.AdamW(model.parameters(),lr=0.003)
    rng=random.Random(MODEL_SEED)
    losses=[]
    for step in range(STEPS):
        if time.monotonic()-start>=MAX_SECONDS:
            raise TimeoutError("worker elapsed limit")
        model.train()
        idx=torch.tensor(rng.sample(range(len(train)),BATCH),device=device)
        optimizer.zero_grad(set_to_none=True)
        loss=nn.functional.binary_cross_entropy_with_logits(model(x[idx]),y[idx])
        if not bool(torch.isfinite(loss)):
            raise ValueError("nonfinite loss")
        loss.backward()
        optimizer.step()
        torch.cuda.synchronize()
        losses.append(float(loss.detach().cpu()))
        if time.monotonic()-start>=MAX_SECONDS:
            raise TimeoutError("worker elapsed limit")
    trained=evaluate()
    torch.cuda.synchronize()
    elapsed=time.monotonic()-start
    if elapsed>=MAX_SECONDS:
        raise TimeoutError("worker elapsed limit")
    report=corpus_report(train,heldout)
    report.update(status="SYNTHETIC_EXPERIMENT_MEASURED_LOCAL", device=torch.cuda.get_device_name(0),
                torch_version=str(torch.__version__), cuda_version=torch.version.cuda,
                steps=STEPS, batch=BATCH, train_loss_first=losses[0], train_loss_last=losses[-1],
                params=sum(p.numel() for p in model.parameters()), elapsed_seconds=elapsed,
                cuda_allocator_limit_bytes=MAX_VRAM, peak_allocated_bytes=torch.cuda.max_memory_allocated(0),
                peak_reserved_bytes=torch.cuda.max_memory_reserved(0), untrained=untrained, trained=trained)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--corpus-only",action="store_true")
    mode.add_argument("--train-cuda",action="store_true")
    mode.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--approve-synthetic-training",action="store_true")
    args=parser.parse_args()
    try:
        if args.corpus_only:
            report=corpus_report(*prepare())
            report["status"]="CORPUS_ONLY_NO_MODEL"
        elif not args.approve_synthetic_training:
            raise ValueError("explicit approval flag required")
        elif args.worker:
            if os.environ.get("WILLAY_EXPERIMENT_WORKER")!="1":
                raise ValueError("worker must be supervised")
            report=train_cuda()
        else:
            env=dict(os.environ, WILLAY_EXPERIMENT_WORKER="1", CUBLAS_WORKSPACE_CONFIG=":4096:8", PYTHONHASHSEED="0")
            proc=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--worker","--approve-synthetic-training"],env=env,timeout=WATCHDOG_SECONDS,check=False)
            return proc.returncode
        print(json.dumps(report,sort_keys=True,allow_nan=False))
        return 0
    except (ValueError,RuntimeError,TimeoutError,ImportError,OSError,subprocess.SubprocessError) as exc:
        print(json.dumps({"status":"HOLD","reason":type(exc).__name__,"production_authority":False,"measurement_verified":False,"proof_verified":False}))
        return 1


if __name__=="__main__":
    raise SystemExit(main())
