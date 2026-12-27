import copy
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nawpaq_simi_taripiy as bridge
from readable_flow import lower_readable
from hatun_flow_readback import emit_readback

def fixture(missing=False):
    state={"schema":bridge.STATE_SCHEMA,"scope":"SYNTHETIC_DECLARATIONS_ONLY","state_id":"1"*64,
        "nawpaq_revision":"a"*40,"manifest_git_blob":"b"*40,
        "inputs":[{"id":"a","label":"Reported"},{"id":"b","label":"Unavailable"}],"required_outputs":["x"]}
    state["state_sha256"]=bridge.digest(bridge.STATE_SCHEMA,state)
    candidate={"schema":bridge.CANDIDATE_SCHEMA,"state_sha256":state["state_sha256"],
        "program":"source a is Reported\nsource b is Unavailable\njoin x from a and b\nshow x\n",
        "predicted_outputs":[{"id":"x","source_labels":["Reported"] if missing else ["Reported","Unavailable"],
                               "contains_unavailable":not missing}]}
    raw=candidate["program"].encode("ascii");ir=lower_readable(raw);rb=emit_readback(ir)
    receipt={"schema":bridge.RECEIPT_SCHEMA,"kind":"SYNTHETIC_STATIC_COMPARISON",
        "state_sha256":state["state_sha256"],"candidate_sha256":bridge.digest(bridge.CANDIDATE_SCHEMA,candidate),
        "program_sha256":hashlib.sha256(raw).hexdigest(),"ir_sha256":rb["flow_result"]["ir_sha256"],
        "readback_sha256":rb["readback_sha256"],
        "comparison":{"output_count":1,"exact_count":0 if missing else 1,"unavailable_expected":1,
                       "unavailable_misses":int(missing),"unavailable_false_positives":0},
        "verdict":"HOLD" if missing else "MATCH_UNQUALIFIED"}
    receipt["receipt_sha256"]=bridge.digest(bridge.RECEIPT_SCHEMA,receipt)
    return {"schema":bridge.SCHEMA,"state":state,"candidate":candidate,"taripiy":receipt},state["state_sha256"]

class TestBridge(unittest.TestCase):
    def setUp(self):
        self.request,self.pin=fixture()
    def run_fixture(self,request=None,pin=None):
        return bridge.run(bridge.canon(request if request is not None else self.request),pin if pin is not None else self.pin,"a"*40,"b"*40)
    def test_no_model_dependency(self):
        self.assertNotIn("torch",sys.modules)
        self.assertNotIn("transformers",sys.modules)
    def test_valid_independent_fixture(self):
        result=self.run_fixture()
        self.assertEqual(result["status"],"MATCH_UNQUALIFIED")
        self.assertEqual(result["comparison"]["unavailable_expected"],1)
        self.assertTrue(all(v is False for v in result["verification"].values()))
        self.assertNotIn("source a",str(result))
    def test_missing_unavailable(self):
        r,p=fixture(missing=True);result=self.run_fixture(r,p)
        self.assertEqual(result["status"],"HOLD")
        self.assertEqual(result["reason"],"PREDICTION_MISMATCH")
        self.assertEqual(result["comparison"]["unavailable_misses"],1)
    def test_absent_taripiy(self):
        self.request["taripiy"]=None
        self.assertEqual(self.run_fixture()["status"],"UNAVAILABLE")
    def test_state_external_pin(self):
        self.assertEqual(self.run_fixture(pin="2"*64)["reason"],"STATE_PIN_MISMATCH")
    def test_state_source_revision(self):
        self.request["state"]["nawpaq_revision"]="f"*40
        self.assertEqual(self.run_fixture()["reason"],"STATE_SOURCE_MISMATCH")
    def test_program_input_drift(self):
        self.request["candidate"]["program"]=self.request["candidate"]["program"].replace("Unavailable","Measured")
        self.assertEqual(self.run_fixture()["reason"],"PROGRAM_SCOPE_MISMATCH")
    def test_program_output_drift(self):
        self.request["candidate"]["program"]=self.request["candidate"]["program"].replace("show x","show a")
        self.assertEqual(self.run_fixture()["reason"],"PROGRAM_SCOPE_MISMATCH")
    def test_unresolved_reference(self):
        self.request["candidate"]["program"]=self.request["candidate"]["program"].replace("from a and b","from a and z")
        self.assertEqual(self.run_fixture()["reason"],"WILLAY_CHECK_HOLD")
    def test_label_duplicates(self):
        self.request["candidate"]["predicted_outputs"][0]["source_labels"]=["Reported","Reported"]
        self.assertEqual(self.run_fixture()["reason"],"NONCANONICAL_LABEL_SET")
    def test_unavailable_flag_forgery(self):
        self.request["candidate"]["predicted_outputs"][0]["contains_unavailable"]=False
        self.assertEqual(self.run_fixture()["reason"],"UNAVAILABLE_FLAG_MISMATCH")
    def test_receipt_drift(self):
        self.request["taripiy"]["comparison"]["exact_count"]=False
        self.assertEqual(self.run_fixture()["reason"],"TARIPIY_COMPARISON_MISMATCH")
    def test_receipt_pin(self):
        self.request["taripiy"]["receipt_sha256"]="f"*64
        self.assertEqual(self.run_fixture()["reason"],"TARIPIY_DIGEST_MISMATCH")
    def test_duplicate_json(self):
        raw=b'{"schema":"x","schema":"y"}'
        self.assertEqual(bridge.run(raw,self.pin,"a"*40,"b"*40)["reason"],"DUPLICATE_JSON_KEY")
    def test_oversize(self):
        self.assertEqual(bridge.run(b"x"*(bridge.MAX_BYTES+1),self.pin,"a"*40,"b"*40)["reason"],"REQUEST_LIMIT")
    def test_cli_verified_exit_and_hold(self):
        path=Path(__file__).resolve().parents[1]/"nawpaq_simi_taripiy.py"
        args=[sys.executable,*(["-O"] if sys.flags.optimize else []),"-B",str(path),"--expected-state-sha256",self.pin,"--expected-nawpaq-revision","a"*40,"--expected-manifest-git-blob","b"*40]
        proc=subprocess.run(args,input=bridge.canon(self.request),capture_output=True,check=False)
        self.assertEqual(proc.returncode,0);self.assertEqual(json.loads(proc.stdout)["status"],"MATCH_UNQUALIFIED")
        self.request["taripiy"]=None
        proc=subprocess.run(args,input=bridge.canon(self.request),capture_output=True,check=False)
        self.assertEqual(proc.returncode,1);self.assertEqual(json.loads(proc.stdout)["status"],"UNAVAILABLE")
