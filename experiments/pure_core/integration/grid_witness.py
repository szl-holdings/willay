"""Select the widest contiguous qualifying sampled run by integer indices.
Independent of COFFEE producer find_band; finite full-precision predicate.
"""
import itertools, math

def select_run(alphas, threshold):
    if not isinstance(alphas,(list,tuple)) or not 1 <= len(alphas) <= 100000:
        raise ValueError("GRID_SIZE")
    if type(threshold) not in (float,int) or not math.isfinite(threshold):
        raise ValueError("THRESHOLD")
    if any(type(a) not in (float,int) or not math.isfinite(a) for a in alphas):
        raise ValueError("NONFINITE_SAMPLE")
    candidates=[]
    for qualifies,group in itertools.groupby(enumerate(alphas),lambda pair:pair[1]>=threshold):
        if qualifies:
            ids=[i for i,_ in group]
            candidates.append((ids[0],ids[-1]))
    if not candidates:return None
    lo,hi=max(candidates,key=lambda r:(r[1]-r[0]+1,-r[0]))
    return {"start_index":lo,"end_index":hi,"grid_size":len(alphas),
            "inclusive_count":hi-lo+1,"tie_rule":"earliest_start","comparison":"full_precision"}

def brute_grid(mask):
    choices=[(i,j) for i in range(len(mask)) for j in range(i,len(mask)) if all(mask[i:j+1])]
    return min(choices,key=lambda r:(-(r[1]-r[0]+1),r[0])) if choices else None

def exhaustive_controls():
    count=0
    for n in range(1,10):
        for mask in itertools.product((False,True),repeat=n):
            selected=select_run([int(v) for v in mask],1)
            want=brute_grid(mask)
            got=None if selected is None else (selected["start_index"],selected["end_index"])
            if got!=want:raise ValueError(("selector_disagrees",mask,got,want))
            if selected is not None and not (0<=got[0]<=got[1]<n and selected["inclusive_count"]==got[1]-got[0]+1):raise ValueError("bounds")
            count+=1
    return count
