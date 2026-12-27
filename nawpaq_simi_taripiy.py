"""Local synthetic-only NAWPAQ/SIMI/TARIPIY/Willay bridge.

This is a declaration projection, not a latent-state export or receipt signer.
Static comparison reuses existing Willay checker and Hatun readback.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys

from evidence_flow import IDENT, LABELS
from readable_flow import lower_readable, ReadableError
from hatun_flow_readback import emit_readback, ReadbackError

SCHEMA="willay.nawpaq-simi-taripiy/v1"
STATE_SCHEMA="willay.nawpaq-declared-synthetic-state/v1"
CANDIDATE_SCHEMA="willay.simi-readable-candidate/v1"
RECEIPT_SCHEMA="willay.taripiy-static-comparison/v1"
MAX_BYTES=128*1024
MAX_PROGRAM=32*1024
MAX_INPUTS=32
MAX_OUTPUTS=16
HEX=re.compile(r"[0-9a-f]{64}")

class Hold(ValueError):
    pass

def require(ok, reason):
    if not ok:raise Hold(reason)

def canon(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def digest(domain,obj):
    return hashlib.sha256((domain+"\0").encode("ascii")+canon(obj)).hexdigest()

def pin(x):
    return type(x) is str and bool(HEX.fullmatch(x)) and any(c!="0" for c in x)

def exact(obj,keys):
    require(type(obj) is dict and set(obj)==set(keys.split()),"INVALID_FIELDS")

def named(x):
    require(type(x) is str and bool(IDENT.fullmatch(x)),"INVALID_IDENTIFIER")
    return x

def labels(x):
    require(type(x) is list and 1<=len(x)<=4 and all(type(v) is str and v in LABELS for v in x),"INVALID_LABEL_SET")
    require(x==sorted(set(x)),"NONCANONICAL_LABEL_SET")
    return x

def names(x,limit):
    require(type(x) is list and 1<=len(x)<=limit,"LIST_LIMIT")
    for v in x:named(v)
    require(x==sorted(set(x)),"NONCANONICAL_NAMES")
    return x

def fields(x):
    require(type(x) is list and 1<=len(x)<=MAX_INPUTS,"INPUT_LIMIT")
    result={}
    for v in x:
        exact(v,"id label")
        key=named(v["id"]);label=v["label"]
        require(type(label) is str and label in LABELS and key not in result,"INVALID_DECLARATION")
        result[key]=label
    require(list(result)==sorted(result),"NONCANONICAL_DECLARATIONS")
    return result

def outputs(rows, ids):
    require(type(rows) is list and len(rows)==len(ids),"OUTPUT_COUNT")
    result={}
    for row in rows:
        exact(row,"id source_labels contains_unavailable")
        key=named(row["id"]);values=labels(row["source_labels"])
        require(type(row["contains_unavailable"]) is bool and row["contains_unavailable"]==("Unavailable" in values),"UNAVAILABLE_FLAG_MISMATCH")
        require(key not in result,"DUPLICATE_OUTPUT")
        result[key]=values
    require(sorted(result)==ids and list(result)==ids,"OUTPUT_ID_MISMATCH")
    return result

def flags():
    return dict(source_identity_verified=False,measurement_verified=False,proof_verified=False,
                signature_verified=False,independent_reviewer_verified=False,production_authority=False)

def seal(domain,obj,key):
    return digest(domain,{k:v for k,v in obj.items() if k!=key})

def prepare(request,expected_state,expected_revision,expected_manifest):
    exact(request,"schema state candidate taripiy")
    require(request["schema"]==SCHEMA,"INVALID_SCHEMA")
    state,candidate=request["state"],request["candidate"]
    exact(state,"schema scope state_id nawpaq_revision manifest_git_blob inputs required_outputs state_sha256")
    require(state["schema"]==STATE_SCHEMA and state["scope"]=="SYNTHETIC_DECLARATIONS_ONLY" and
            type(expected_revision) is str and re.fullmatch(r"[0-9a-f]{40}",expected_revision) and expected_revision!="0"*40 and
            type(expected_manifest) is str and re.fullmatch(r"[0-9a-f]{40}",expected_manifest) and expected_manifest!="0"*40 and
            state["nawpaq_revision"]==expected_revision and state["manifest_git_blob"]==expected_manifest and pin(state["state_id"]),
            "STATE_SOURCE_MISMATCH")
    source=fields(state["inputs"]);ids=names(state["required_outputs"],MAX_OUTPUTS)
    sha=seal(STATE_SCHEMA,state,"state_sha256")
    require(pin(expected_state) and sha==expected_state==state["state_sha256"],"STATE_PIN_MISMATCH")
    exact(candidate,"schema state_sha256 program predicted_outputs")
    require(candidate["schema"]==CANDIDATE_SCHEMA and candidate["state_sha256"]==sha,"CANDIDATE_BINDING_MISMATCH")
    predicted=outputs(candidate["predicted_outputs"],ids)
    program=candidate["program"]
    require(type(program) is str,"INVALID_PROGRAM")
    try:raw=program.encode("ascii")
    except UnicodeError:raise Hold("INVALID_PROGRAM_ENCODING") from None
    require(0<len(raw)<=MAX_PROGRAM,"PROGRAM_LIMIT")
    ir=lower_readable(raw)
    doc=json.loads(ir)
    # Validate source declarations independently of order used in readable syntax.
    declarations=doc["inputs"]
    require(len(declarations)==len(source) and len({v["id"] for v in declarations})==len(source)
            and {v["id"]:v["label"] for v in declarations}==source and sorted(doc["outputs"])==ids,
            "PROGRAM_SCOPE_MISMATCH")
    readback=emit_readback(ir)
    flow=readback["flow_result"]
    require(flow["status"]=="STATIC_CHECKED_UNQUALIFIED","WILLAY_CHECK_HOLD")
    actual=outputs(sorted(flow["outputs"],key=lambda v:v["id"]),ids)
    exact_count=sum(actual[k]==predicted[k] for k in ids)
    expected_unavailable=sum("Unavailable" in actual[k] for k in ids)
    unavailable_misses=sum("Unavailable" in actual[k] and "Unavailable" not in predicted[k] for k in ids)
    unavailable_false_positives=sum("Unavailable" not in actual[k] and "Unavailable" in predicted[k] for k in ids)
    counts={"output_count":len(ids),"exact_count":exact_count,"unavailable_expected":expected_unavailable,
            "unavailable_misses":unavailable_misses,"unavailable_false_positives":unavailable_false_positives}
    candidate_sha=digest(CANDIDATE_SCHEMA,candidate)
    result={"schema":SCHEMA,"state_sha256":sha,"candidate_sha256":candidate_sha,
            "program_sha256":hashlib.sha256(raw).hexdigest(),"ir_sha256":flow["ir_sha256"],
            "readback_sha256":readback["readback_sha256"],"comparison":counts,
            "verification":flags()}
    expected_receipt={"schema":RECEIPT_SCHEMA,"kind":"SYNTHETIC_STATIC_COMPARISON",
                      **{k:result[k] for k in ("state_sha256","candidate_sha256","program_sha256","ir_sha256","readback_sha256")},
                      "comparison":counts,"verdict":"MATCH_UNQUALIFIED" if exact_count==len(ids) else "HOLD"}
    return result,expected_receipt

def compare(request,expected_state,expected_revision,expected_manifest):
    result,expected=prepare(request,expected_state,expected_revision,expected_manifest)
    receipt=request["taripiy"]
    if receipt is None:
        return dict(result,status="UNAVAILABLE",reason="TARIPIY_RECEIPT_UNAVAILABLE",receipt_sha256=None)
    exact(receipt,"schema kind state_sha256 candidate_sha256 program_sha256 ir_sha256 readback_sha256 comparison verdict receipt_sha256")
    received_body={k:v for k,v in receipt.items() if k!="receipt_sha256"}
    require(canon(received_body)==canon(expected),"TARIPIY_COMPARISON_MISMATCH")
    expected_sha=digest(RECEIPT_SCHEMA,expected)
    require(receipt["receipt_sha256"]==expected_sha,"TARIPIY_DIGEST_MISMATCH")
    return dict(result,status=expected["verdict"],reason=None if expected["verdict"]=="MATCH_UNQUALIFIED" else "PREDICTION_MISMATCH",
                receipt_sha256=expected_sha)

def _pairs(pairs):
    obj={}
    for k,v in pairs:
        require(k not in obj,"DUPLICATE_JSON_KEY");obj[k]=v
    return obj

def _number(s):
    require(s.isascii() and s.isdecimal() and len(s)<=4,"INVALID_NUMBER")
    return int(s)

def _reject(_):
    raise Hold("INVALID_NUMBER")

def run(raw, expected_state, expected_revision, expected_manifest):
    try:
        require(type(raw) is bytes and 0<len(raw)<=MAX_BYTES,"REQUEST_LIMIT")
        request=json.loads(raw.decode("ascii"),object_pairs_hook=_pairs, parse_int=_number,parse_float=_reject,parse_constant=_reject)
        return compare(request,expected_state,expected_revision,expected_manifest)
    except Hold as err:reason=str(err)
    except (ReadableError,ReadbackError):reason="WILLAY_CHECK_HOLD"
    except (ValueError,TypeError,KeyError,RecursionError,UnicodeError,OverflowError):reason="INVALID_REQUEST"
    return {"schema":SCHEMA,"status":"HOLD","reason":reason,"verification":flags()}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--expected-state-sha256",required=True,help="externally communicated exact declaration digest; not a signature")
    ap.add_argument("--expected-nawpaq-revision",required=True,help="externally pinned source revision")
    ap.add_argument("--expected-manifest-git-blob",required=True,help="externally pinned source manifest blob")
    args=ap.parse_args()
    result=run(sys.stdin.buffer.read(MAX_BYTES+1),args.expected_state_sha256,args.expected_nawpaq_revision,args.expected_manifest_git_blob)
    print(canon(result).decode("ascii"))
    return 0 if result["status"]=="MATCH_UNQUALIFIED" else 1

if __name__=="__main__":raise SystemExit(main())
