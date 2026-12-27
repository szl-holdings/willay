"""Willay compositional graph learner v2. Source-only, run only on approved Blackwell.

No download or network. CPU corpus admission incurs no torch import. This is not
a checker replacement: exact semantic oracle remains readable_flow/evidence_flow.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import re
import signal
import socket
import subprocess
import sys
import time

BASE = "9961aa0fd49fbdcf36ab2f15fb0a8558bd8de309"
LABELS = ("Measured","Reported","Synthetic","Unavailable")
TRAIN_SEED, TEST_SEED, MODEL_SEED = 271856, 781923, 19744
TRAIN_FAMILIES = ("chain","fan","pair","diamond_dev")
TEST_FAMILIES = ("shared4","dead5","reordered4","wide5")
MAX_N, STEPS, BATCH, ROUNDS = 16, 160, 48, 7
MAX_ALLOC = 512 * 1024 * 1024
REPO = Path(__file__).resolve().parents[2]
ORACLE_SHA = {"readable_flow.py":"6a3126af2fd8f59229a7a843ea4f96970002a21be40932bac0aab2eb5659f31f",
              "evidence_flow.py":"e98c40729c575317cbd4a04c68e15bf6e7646d068bb5a042a4e8b3eef7cec16c"}
for name, expected in ORACLE_SHA.items():
    if hashlib.sha256((REPO/name).read_bytes()).hexdigest()!=expected:
        raise RuntimeError("ORACLE_SOURCE_MISMATCH")
sys.path.insert(0, str(REPO))
from readable_flow import lower_readable
from evidence_flow import check_flow


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()


def generate(family, rng, serial):
    nsource = 2 + (serial % 2) if family in TRAIN_FAMILIES else (4 if family.endswith("4") else 5)
    names = ["s"+str(i)+"_"+str(serial) for i in range(nsource)]
    labels = [rng.choice(LABELS) for _ in names]
    source = [f"source {k} is {v}" for k,v in zip(names,labels)]
    nodes=[]
    def op(name,refs):
        nodes.append(("link" if len(refs)==1 else "join")+" "+name+" from "+" and ".join(refs))
        return name
    t=names[:]
    if family=="chain":
        out=op("n0",t[:2]);out=op("n1",[out]);out=op("n2",[out,t[-1]]) if nsource==3 else op("n2",[out])
    elif family=="fan":
        a=op("n0",[t[0]]);b=op("n1",[t[1]]);out=op("n2",[a,b]+t[2:])
    elif family=="pair":
        out=op("n0",t[:2]);op("n1",[t[-1]])
    elif family=="diamond_dev":
        a=op("n0",t[:2]);b=op("n1",[a]);c=op("n2",[a,t[-1]]);out=op("n3",[b,c])
    elif family=="shared4":
        a=op("n0",t[:2]);b=op("n1",[a,t[2]]);c=op("n2",[a,t[3]]);out=op("n3",[b,c])
    elif family=="dead5":
        a=op("dead0",t[3:]);op("dead1",[a,t[2]]);b=op("n0",t[:2]);out=op("n1",[b])
    elif family=="reordered4":
        rng.shuffle(source)
        branches=[("n0",t[:2]),("n1",t[2:])];rng.shuffle(branches)
        for k,refs in branches:op(k,refs)
        out=op("n2",["n1","n0"])
    elif family=="wide5":
        a=op("n0",t[:3]);b=op("n1",[a,t[3],t[4]]);out=op("n2",[a,b])
    else:raise ValueError("UNKNOWN_FAMILY")
    return ("\n".join(source+nodes+[f"show {out}"])+"\n").encode("ascii")


def encode(raw):
    canonical_ir=lower_readable(raw)
    verdict=check_flow(canonical_ir)
    if verdict["status"]!="STATIC_CHECKED_UNQUALIFIED" or len(verdict["outputs"])!=1:
        raise ValueError("ORACLE_HOLD")
    doc=json.loads(canonical_ir)
    items=doc["inputs"]+doc["nodes"]
    if len(items)>MAX_N:raise ValueError("GRAPH_LIMIT")
    ids={n["id"]:i for i,n in enumerate(items)}
    x=[[0.0]*7 for _ in range(MAX_N)]
    a=[[0.0]*MAX_N for _ in range(MAX_N)]
    for i,n in enumerate(doc["inputs"]):
        x[i][LABELS.index(n["label"])]=1.0;x[i][4]=1.0
    for j,n in enumerate(doc["nodes"],len(doc["inputs"])):
        x[j][5 if n["op"]=="alias" else 6]=1.0
        for ref in n["refs"]:a[j][ids[ref]]=1.0
    out=ids[doc["outputs"][0]]
    y=[int(k in verdict["outputs"][0]["source_labels"]) for k in LABELS]
    baseline=[int(any(row[k] for row in x)) for k in range(4)]
    # Features contain declared labels and edges only, not oracle result.
    return {"x":x,"a":a,"out":out,"y":y,"baseline":baseline,
            "ir_sha256":verdict["ir_sha256"]}


def corpus():
    sets={}
    for split, families,seed,total in [("train",TRAIN_FAMILIES,TRAIN_SEED,480),("test",TEST_FAMILIES,TEST_SEED,160)]:
        rng=random.Random(seed);rows=[]
        for k in range(total):
            family=families[k%len(families)]
            raw=generate(family,rng,k+10000*(split=="test"))
            row=encode(raw);row.update(family=family,source_sha256=hashlib.sha256(raw).hexdigest())
            rows.append(row)
        sets[split]=rows
    train,test=sets["train"],sets["test"]
    if {r["ir_sha256"] for r in train}&{r["ir_sha256"] for r in test}:raise ValueError("SPLIT_OVERLAP")
    if hashlib.sha256(canonical(sets)).hexdigest()!="8dde660e8e26600467ad25d54251358639b723f02f4189d02cc3035b00fdfd64":
        raise RuntimeError("CORPUS_LOCK_MISMATCH")
    return sets


def metrics(rows,predictions):
    def stat(indices):
        exact=miss=fp=positive=0
        for i in indices:
            y=rows[i]["y"];p=predictions[i]
            exact+=int(p==y);positive+=y[3];miss+=int(y[3] and not p[3]);fp+=int(not y[3] and p[3])
        return dict(n=len(indices),exact=exact,unavailable_positive=positive,unavailable_misses=miss,unavailable_false_positive=fp)
    groups={"all":stat(list(range(len(rows))))}
    for family in sorted({r["family"] for r in rows}):
        groups[family]=stat([i for i,r in enumerate(rows) if r["family"]==family])
    return groups


def admission(host,gpu_uuid,lease):
    if not host or socket.gethostname()!=host or not re.fullmatch(r"GPU-[0-9a-fA-F-]{36}",gpu_uuid or "") or not lease:
        raise RuntimeError("HOST_UUID_AND_EXTERNAL_LEASE_REQUIRED")
    if os.environ.get("CUDA_VISIBLE_DEVICES")!=gpu_uuid:raise RuntimeError("EXACT_CUDA_UUID_REQUIRED")
    rows=subprocess.run(["nvidia-smi","--query-gpu=uuid,name,memory.total","--format=csv,noheader,nounits"],check=True,capture_output=True,text=True,timeout=5).stdout.splitlines()
    matches=[r.split(",") for r in rows if r.split(",")[0].strip()==gpu_uuid]
    if len(matches)!=1 or len(matches[0])!=3 or "blackwell" not in matches[0][1].lower():raise RuntimeError("BLACKWELL_REQUIRED")
    if int(matches[0][2])<1024:raise RuntimeError("VRAM_REQUIRED")
    apps=subprocess.run(["nvidia-smi","--query-compute-apps=gpu_uuid,pid","--format=csv,noheader,nounits"],check=True,capture_output=True,text=True,timeout=5).stdout.splitlines()
    if any(r.split(",")[0].strip()==gpu_uuid for r in apps):raise RuntimeError("GPU_BUSY")
    return int(matches[0][2])*1024*1024


MIN_FREE_MIB = 12 * 1024
MAX_START_UTIL = 5
MAX_START_TEMP = 75
MAX_MANIFEST_BYTES = 16384
MAX_MANIFEST_SECONDS = 300


def _unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise RuntimeError("DUPLICATE_MANIFEST_KEY")
        out[k] = v
    return out


def load_resident_manifest(path, pin, host, uuid, lease, now=None):
    # The digest must be communicated by the owner-approved lease controller.
    # This local pin is not an authenticated lease service.
    if not re.fullmatch(r"[0-9a-f]{64}", pin or ""):
        raise RuntimeError("RESIDENT_PIN_REQUIRED")
    with Path(path).open("rb") as handle:
        raw = handle.read(MAX_MANIFEST_BYTES + 1)
    if not raw or len(raw) > MAX_MANIFEST_BYTES or hashlib.sha256(raw).hexdigest() != pin:
        raise RuntimeError("RESIDENT_PIN_MISMATCH")
    data = json.loads(raw, object_pairs_hook=_unique_pairs)
    if type(data) is not dict or set(data) != {"schema","host","gpu_uuid","lease_id","issued_at","expires_at","residents"}:
        raise RuntimeError("RESIDENT_MANIFEST_SHAPE")
    clock = time.time() if now is None else now
    if (data["schema"] != "willay.graph-resident-admission/v1" or
            (data["host"],data["gpu_uuid"],data["lease_id"]) != (host,uuid,lease) or
            type(data["issued_at"]) is not int or type(data["expires_at"]) is not int or
            not data["issued_at"] <= clock < data["expires_at"] or
            not 0 < data["expires_at"]-data["issued_at"] <= MAX_MANIFEST_SECONDS):
        raise RuntimeError("RESIDENT_LEASE_MISMATCH")
    residents = data["residents"]
    if type(residents) is not list or not 1 <= len(residents) <= 32:
        raise RuntimeError("RESIDENT_SET_REQUIRED")
    seen = {}
    for row in residents:
        if (type(row) is not dict or set(row) != {"pid","process_name","used_mib","start_ticks"} or
                type(row["pid"]) is not int or row["pid"] <= 0 or row["pid"] in seen or
                type(row["used_mib"]) is not int or row["used_mib"] < 0 or
                type(row["start_ticks"]) is not int or row["start_ticks"] <= 0 or
                type(row["process_name"]) is not str or not 0 < len(row["process_name"]) <= 512):
            raise RuntimeError("RESIDENT_ROW_INVALID")
        seen[row["pid"]] = (row["process_name"],row["used_mib"],row["start_ticks"])
    return seen


def proc_start_ticks(pid):
    # /proc pid stat field 22; parse after the last closing paren in comm.
    with Path(f"/proc/{pid}/stat").open() as handle:
        raw = handle.read(4096)
    parts = raw.rsplit(")", 1)[1].split()
    return int(parts[19])


def smi(query):
    result = subprocess.run(["nvidia-smi",query,"--format=csv,noheader,nounits"],
                            check=True,capture_output=True,text=True,timeout=3)
    return [[v.strip() for v in row] for row in csv.reader(result.stdout.splitlines())]


def resident_admission(host, uuid, lease, manifest, pin, *, self_pid=None):
    if not host or socket.gethostname()!=host or not lease or not re.fullmatch(r"GPU-[0-9a-fA-F-]{36}",uuid or ""):
        raise RuntimeError("HOST_UUID_AND_EXTERNAL_LEASE_REQUIRED")
    if os.environ.get("CUDA_VISIBLE_DEVICES") != uuid:
        raise RuntimeError("EXACT_CUDA_UUID_REQUIRED")
    expected=load_resident_manifest(manifest,pin,host,uuid,lease)
    if self_pid is not None and self_pid in expected:
        raise RuntimeError("OWN_PID_IN_RESIDENT_SET")
    gpu=[r for r in smi("--query-gpu=uuid,name,memory.total,memory.free,utilization.gpu,temperature.gpu") if r and r[0]==uuid]
    if len(gpu)!=1 or len(gpu[0])!=6 or "blackwell" not in gpu[0][1].lower():
        raise RuntimeError("BLACKWELL_REQUIRED")
    total,free,util,temp=map(int,gpu[0][2:])
    if not (total>=MIN_FREE_MIB and MIN_FREE_MIB<=free<=total and
            0<=util<=MAX_START_UTIL and 0<temp<=MAX_START_TEMP):
        raise RuntimeError("RESIDENT_START_HEALTH_HOLD")
    actual={};saw_own=False
    for row in smi("--query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory"):
        if not row or row[0]!=uuid:continue
        if len(row)!=4:raise RuntimeError("RESIDENT_QUERY_INVALID")
        pid=int(row[1])
        if pid==self_pid:
            if saw_own:raise RuntimeError("OWN_PID_DUPLICATE")
            saw_own=True;continue
        if pid in actual:raise RuntimeError("RESIDENT_PID_DUPLICATE")
        actual[pid]=(row[2],int(row[3]),proc_start_ticks(pid))
    if actual!=expected or (self_pid is not None and not saw_own):
        raise RuntimeError("RESIDENCY_CHANGED")
    # Recheck time and pinned manifest after metadata read.
    if load_resident_manifest(manifest,pin,host,uuid,lease)!=expected:
        raise RuntimeError("RESIDENT_MANIFEST_CHANGED")
    return total*1024*1024


def startup(args, self_pid=None):
    if bool(args.resident_manifest)!=bool(args.resident_sha256):
        raise RuntimeError("BOTH_RESIDENT_ARGS_REQUIRED")
    if args.resident_manifest:
        return resident_admission(args.host,args.gpu_uuid,args.lease,args.resident_manifest,args.resident_sha256,self_pid=self_pid)
    if self_pid is not None:
        raise RuntimeError("UNEXPECTED_RESIDENT_MODE")
    return admission(args.host,args.gpu_uuid,args.lease)


def require_scheduler_lease():
    """HOLD until a real independently verified scheduler lease is wired.

    A caller's nonempty --lease and manifest digest are not authority.
    Do not replace this with a CLI flag or a synthetic fixture.
    """
    raise RuntimeError("EXTERNAL_SCHEDULER_LEASE_VERIFIER_REQUIRED")


def train(args, sets):
    require_scheduler_lease()
    total=startup(args)
    if not hasattr(signal,"SIGALRM"):raise RuntimeError("POSIX_WATCHDOG_REQUIRED")
    def expire(*_):raise TimeoutError("WATCHDOG")
    signal.signal(signal.SIGALRM,expire);signal.alarm(80)
    try:
        import torch
        if not torch.cuda.is_available() or torch.cuda.device_count()!=1:raise RuntimeError("CUDA_ONLY")
        torch.cuda.set_per_process_memory_fraction(MAX_ALLOC/total,0)
        torch.cuda.reset_peak_memory_stats(0)
        torch.manual_seed(MODEL_SEED);torch.cuda.manual_seed_all(MODEL_SEED)
        device=torch.device("cuda:0")
        class GNN(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.seed=torch.nn.Linear(7,24)
                self.step=torch.nn.Sequential(torch.nn.Linear(31,48),torch.nn.ReLU(),torch.nn.Linear(48,24))
                self.read=torch.nn.Linear(24,4)
            def forward(self,x,a,out):
                s=self.seed(x);h=s
                for _ in range(ROUNDS):
                    messages=torch.bmm(a,h)
                    update=self.step(torch.cat((x,messages),dim=-1))
                    h=torch.where(x[:,:,4:5]>0,s,update)
                return self.read(h[torch.arange(h.shape[0],device=x.device),out])
        def tensors(rows):
            return (torch.tensor([r["x"] for r in rows],dtype=torch.float32,device=device),
                    torch.tensor([r["a"] for r in rows],dtype=torch.float32,device=device),
                    torch.tensor([r["out"] for r in rows],dtype=torch.long,device=device),
                    torch.tensor([r["y"] for r in rows],dtype=torch.float32,device=device))
        net=GNN().to(device);opt=torch.optim.Adam(net.parameters(),lr=0.003)
        if args.resident_manifest:
            startup(args,self_pid=os.getpid())
        x,a,o,y=tensors(sets["train"]);rng=random.Random(MODEL_SEED)
        for _ in range(STEPS):
            idx=torch.tensor(rng.sample(range(len(x)),BATCH),device=device)
            opt.zero_grad(set_to_none=True)
            loss=torch.nn.functional.binary_cross_entropy_with_logits(net(x[idx],a[idx],o[idx]),y[idx])
            if not torch.isfinite(loss).item():raise RuntimeError("NONFINITE_LOSS")
            loss.backward();opt.step()
            if torch.cuda.max_memory_reserved()>MAX_ALLOC:raise RuntimeError("MEMORY_LIMIT")
        net.eval();rows=sets["test"]
        with torch.no_grad():
            x,a,o,y=tensors(rows);p=(net(x,a,o)>=0).int().cpu().tolist()
        torch.cuda.synchronize()
        peak=torch.cuda.max_memory_reserved()
        if peak>MAX_ALLOC:raise RuntimeError("MEMORY_LIMIT")
        result={"learned":metrics(rows,p),"baseline":metrics(rows,[r["baseline"] for r in rows]),
                "steps":STEPS,"peak_reserved_bytes":peak,"resident_manifest_sha256":args.resident_sha256,
                "other_training_observation":"UNKNOWN","parameter_count":sum(p.numel() for p in net.parameters())}
        if args.checkpoint_dir:
            if importlib.util.find_spec("safetensors") is None:raise RuntimeError("SAFETENSORS_NOT_INSTALLED")
            root=Path.home()/ "szl-ops-evidence"
            target=Path(args.checkpoint_dir).expanduser()
            if root.is_symlink() or not root.is_dir() or target.parent.resolve()!=root.resolve() or not target.name.startswith("willay-graph-v2-"):
                raise RuntimeError("CHECKPOINT_PATH_DENIED")
            from safetensors.torch import save_file
            target.mkdir(mode=0o700,exist_ok=False)
            path=target/"weights.safetensors"
            save_file({k:v.detach().cpu().contiguous() for k,v in net.state_dict().items()},str(path))
            result["checkpoint_sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
        return result
    finally:signal.alarm(0)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--execute",action="store_true");ap.add_argument("--host");ap.add_argument("--gpu-uuid")
    ap.add_argument("--lease",help="external owner-verified lease ID, not validated by this script")
    ap.add_argument("--resident-manifest");ap.add_argument("--resident-sha256");ap.add_argument("--checkpoint-dir");ap.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    args=ap.parse_args()
    if args.execute or args.worker:
        require_scheduler_lease()
    if args.checkpoint_dir and not args.execute:raise RuntimeError("EXECUTION_REQUIRED")
    sets=corpus();report={"base":BASE,"seed_train":TRAIN_SEED,"seed_test":TEST_SEED,"seed_model":MODEL_SEED,
        "corpus_sha256":hashlib.sha256(canonical(sets)).hexdigest(),
        "counts":{k:len(v) for k,v in sets.items()},"status":"CORPUS_ONLY",
        "baseline":metrics(sets["test"],[r["baseline"] for r in sets["test"]])}
    if args.execute and not args.worker:
        startup(args)
        subprocess.run([sys.executable,"-B",__file__,*sys.argv[1:],"--worker"],check=True,timeout=90);return
    if args.worker:
        if not args.execute:raise RuntimeError("EXECUTION_REQUIRED")
        report.update(train(args,sets),status="EXPERIMENT_ONLY")
    print(json.dumps(report,sort_keys=True))
if __name__=="__main__":main()
