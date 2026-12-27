import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evidence_flow import check_flow, MAX_BYTES
from hatun_flow_readback import emit_readback, verify_readback, ReadbackError, MAX_RESPONSE_BYTES

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "hatun_flow_readback.py"
DOC = {"schema":"willay.evidence-flow/v1","inputs":[{"id":"a","label":"Measured"},{"id":"b","label":"Unavailable"}],
       "nodes":[{"id":"c","op":"combine","refs":["a","b"],"effects":[]}],"outputs":["c"]}
def enc(v):return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode()
RAW=enc(DOC)

class Readback(unittest.TestCase):
    def run_cli(self,*args,raw=None):
        opts=["-O"] if not __debug__ else []
        p=subprocess.run([sys.executable,*opts,"-B",str(SCRIPT),*map(str,args)],input=raw,
                         capture_output=True,timeout=10,cwd=ROOT)
        return p.returncode,json.loads(p.stdout)
    def verify_cli(self,raw,response):
        with tempfile.TemporaryDirectory() as td:
            i=Path(td)/"input";o=Path(td)/"response";i.write_bytes(raw);o.write_bytes(response)
            return self.run_cli("verify","--input",i,"--response",o)
    def test_entrypoint_positive_and_distinct_binding(self):
        rc,envelope=self.run_cli("emit",raw=RAW)
        self.assertEqual(rc,0)
        self.assertEqual(envelope["input"],{"raw_size":len(RAW),"raw_sha256":hashlib.sha256(RAW).hexdigest()})
        self.assertEqual(envelope["flow_result"],check_flow(RAW))
        self.assertEqual(envelope["flow_result"]["outputs"][0]["source_labels"],["Measured","Unavailable"])
        self.assertTrue(envelope["flow_result"]["outputs"][0]["contains_unavailable"])
        self.assertTrue(all(type(v) is bool and not v for v in envelope["verification"].values()))
        rc,result=self.verify_cli(RAW,enc(envelope))
        self.assertEqual((rc,result["status"]),(0,"MATCH_UNQUALIFIED"))
        self.assertEqual(result["ir_sha256"],check_flow(RAW)["ir_sha256"])
        raw2=b" "+RAW+b"\n"
        other=emit_readback(raw2)
        self.assertEqual(other["flow_result"]["ir_sha256"],envelope["flow_result"]["ir_sha256"])
        self.assertNotEqual(other["input"],envelope["input"])
        self.assertEqual(self.verify_cli(raw2,enc(envelope))[0],1)
    def test_tamper_and_exact_types(self):
        for transform in (
            lambda e:e["input"].update(raw_size=True),
            lambda e:e["verification"].update(proof_verified=0),
            lambda e:e["flow_result"].update(production_authority=True),
            lambda e:e["flow_result"]["outputs"][0].update(contains_unavailable=1),
            lambda e:e["flow_result"]["outputs"][0].update(source_labels=["Measured"]),
            lambda e:e["flow_result"].update(ir_sha256="0"*64),
            lambda e:e.update(readback_sha256="0"*64),
            lambda e:e.update(extra=False)):
            e=emit_readback(RAW);transform(e)
            self.assertEqual(self.verify_cli(RAW,enc(e))[0],1)
    def test_malformed_and_bounded_response(self):
        good=enc(emit_readback(RAW))
        for bad in (b'{"x":1,"\\u0078":2}',b'{"x":NaN}',b'{"x":1e99}',b'\xff',
                    b"["*40+b"]"*40,b" "* (MAX_RESPONSE_BYTES+1),good[:-1]):
            self.assertEqual(self.verify_cli(RAW,bad)[0],1)
    def test_invalid_graph_matches_hold_without_promotion(self):
        for raw in (b"",b"{}",b'{"schema":"x","schema":"x"}', b'\xff'):
            rc,envelope=self.run_cli("emit",raw=raw)
            self.assertEqual(rc,1)
            self.assertEqual(envelope["flow_result"]["status"],"HOLD")
            self.assertIsNone(envelope["flow_result"]["ir_sha256"])
            rc,match=self.verify_cli(raw,enc(envelope))
            self.assertEqual((rc,match["status"]),(1,"MATCHED_FLOW_HOLD"))
        rc,e=self.run_cli("emit",raw=b" "*(MAX_BYTES+1))
        self.assertEqual((rc,e["status"]),(1,"HOLD"))
        self.assertNotIn("input",e)
    def test_recomputed_hash_not_enough(self):
        # A self-consistent attacker response cannot override the local checker.
        import hatun_flow_readback as a
        e=emit_readback(RAW)
        e["flow_result"]["outputs"][0]["source_labels"]=["Synthetic"]
        body={k:v for k,v in e.items() if k!="readback_sha256"}
        e["readback_sha256"]=a._sha(a.DOMAIN+a._canon(body))
        with self.assertRaises(ReadbackError):verify_readback(RAW,enc(e))
    def test_exact_input_limit_and_max_output_transport(self):
        doc={"schema":"willay.evidence-flow/v1","inputs":[{"id":"a"+str(i)+"x"*55,"label":"Measured"} for i in range(128)],"nodes":[],"outputs":["a"+str(i)+"x"*55 for i in range(128)]}
        raw=enc(doc)
        raw+=b" "*(MAX_BYTES-len(raw))
        rc,e=self.run_cli("emit",raw=raw)
        self.assertEqual(rc,0)
        self.assertEqual(e["input"]["raw_size"],MAX_BYTES)
        self.assertEqual(len(e["flow_result"]["outputs"]),128)
        self.assertLessEqual(len(enc(e)),MAX_RESPONSE_BYTES)
        self.assertEqual(self.verify_cli(raw,enc(e))[0],0)

    def test_same_output_different_input_rejected(self):
        # Independent raw byte scope prevents swapping distinct but equivalent graphs.
        raw2=RAW.replace(b'"a"',b'"d"')
        self.assertEqual(self.verify_cli(raw2,enc(emit_readback(RAW)))[0],1)

if __name__=="__main__":unittest.main()
