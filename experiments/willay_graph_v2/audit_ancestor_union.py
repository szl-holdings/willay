"""CPU-only graph-v2 structural audit and exact output-ancestor baseline.

Consumes frozen x/a/out features only. Oracle y is accessed solely for scoring.
No trainer, model, provider, or GPU calls.
"""
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import train_graph as v2

MAX_PERMUTATIONS=100000

def graph(x,a,out):
    n=v2.MAX_N
    def bit(v):return type(v) in (int,float) and v in (0,1)
    if (type(x) is not list or len(x)!=n or type(a) is not list or len(a)!=n or
            type(out) is not int or not 0<=out<n or
            any(type(r) is not list or len(r)!=7 or not all(bit(v) for v in r) for r in x) or
            any(type(r) is not list or len(r)!=n or not all(bit(v) for v in r) for r in a)):
        raise ValueError("FEATURE_SHAPE")
    active={i for i,r in enumerate(x) if any(r)}
    if out not in active:raise ValueError("OUTPUT_MISSING")
    refs={i:tuple(j for j,v in enumerate(a[i]) if v) for i in range(n)}
    for i in range(n):
        if i not in active:
            if refs[i]:raise ValueError("PADDED_EDGE")
            continue
        r=x[i]
        if sum(r[4:])!=1 or (r[4] and sum(r[:4])!=1) or (not r[4] and any(r[:4])):
            raise ValueError("TYPE_INVALID")
        if any(j not in active for j in refs[i]):raise ValueError("EDGE_MISSING")
        if (r[4] and refs[i]) or (r[5] and len(refs[i])!=1) or (r[6] and len(refs[i])<2):
            raise ValueError("ARITY_INVALID")
    # Check the full graph, including unreachable branches, without relying on
    # declaration ordering. DFS is bounded by MAX_N.
    visiting=set();done=set()
    def check(i):
        if i in visiting:raise ValueError("CYCLE")
        if i in done:return
        visiting.add(i)
        for j in refs[i]:check(j)
        visiting.remove(i);done.add(i)
    for i in sorted(active):check(i)
    return active,refs

def ancestor_union(x,a,out):
    active,refs=graph(x,a,out)
    visited=set();stack=[out];labels=[0]*4
    while stack:
        i=stack.pop()
        if i in visited:continue
        visited.add(i)
        if x[i][4]:
            for k in range(4):labels[k]=max(labels[k],int(x[i][k]))
        stack.extend(refs[i])
    return labels

@lru_cache(maxsize=4096)
def _fingerprint(x_tuple,a_tuple,out,include_labels):
    x=[list(r) for r in x_tuple];a=[list(r) for r in a_tuple]
    active,refs=graph(x,a,out)
    colors=defaultdict(list)
    for i in active:
        kind="source" if x[i][4] else "alias" if x[i][5] else "combine"
        label=str(x[i][:4].index(1)) if include_labels and kind=="source" else ""
        color=(kind,label,int(i==out),len(refs[i]),sum(i in refs[j] for j in active))
        colors[color].append(i)
    classes=[tuple(sorted(colors[c])) for c in sorted(colors)]
    budget=math.prod(math.factorial(len(c)) for c in classes)
    if budget>MAX_PERMUTATIONS:raise ValueError("FINGERPRINT_SEARCH_LIMIT")
    best=None
    for groups in itertools.product(*(itertools.permutations(c) for c in classes)):
        order=tuple(itertools.chain.from_iterable(groups))
        edge_bits="".join(str(int(a[i][j])) for i in order for j in order)
        if best is None or edge_bits<best:best=edge_bits
    body={"domain":"willay.graph-v2.structural-fingerprint/v1",
          "labeled":include_labels,"colors":[[list(c),len(colors[c])] for c in sorted(colors)],
          "canonical_edges":best}
    return hashlib.sha256(v2.canonical(body)).hexdigest()

def fingerprint(x,a,out,*,include_labels=False):
    # Validate raw input before lookup: bool/int/float and other numeric types
    # can compare equal in tuple cache keys even when the raw input is invalid.
    if type(include_labels) is not bool:
        raise ValueError("FINGERPRINT_LABEL_FLAG")
    graph(x,a,out)
    # Accepted int/float 0/1 features denote the same graph; explicitly
    # normalize only after validation. The cached helper is internal.
    return _fingerprint(tuple(tuple(int(v) for v in r) for r in x),
                        tuple(tuple(int(v) for v in r) for r in a),out,include_labels)

def report():
    sets=v2.corpus()
    train,test=sets["train"],sets["test"]
    predictions=[ancestor_union(r["x"],r["a"],r["out"]) for r in test]
    exact=v2.metrics(test,predictions)
    global_union=v2.metrics(test,[r["baseline"] for r in test])
    def describe(rows):
        by=defaultdict(list)
        for r in rows:by[r["family"]].append(r)
        by["all"]=rows
        result={};keys={}
        for family,subset in sorted(by.items()):
            shapes={fingerprint(r["x"],r["a"],r["out"]) for r in subset}
            labeled={fingerprint(r["x"],r["a"],r["out"],include_labels=True) for r in subset}
            counts=Counter(sum(int(v[4]) for v in r["x"]) for r in subset)
            result[family]={"rows":len(subset),"unique_structures":len(shapes),
                            "unique_labeled_structures":len(labeled),
                            "source_counts":dict(sorted(counts.items()))}
            keys[family]=(shapes,labeled)
        return result,keys["all"]
    tr,tk=describe(train);te,ek=describe(test)
    return {"status":"CPU_REGRESSION_ONLY","corpus_sha256":hashlib.sha256(v2.canonical(sets)).hexdigest(),
            "ancestor_union":exact,"global_union":global_union,
            "structure_counts":{"train":tr,"test":te},
            "cross_split_overlap":{"structures":len(tk[0]&ek[0]),"labeled_structures":len(tk[1]&ek[1])},
            "learned_model_executed":False,"production_authority":False}

if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True))
