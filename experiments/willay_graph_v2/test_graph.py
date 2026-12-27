from __future__ import annotations
import copy
import importlib.util
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch
P=Path(__file__).with_name("train_graph.py")
spec=importlib.util.spec_from_file_location("willay_graph",P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class TestCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.sets=m.corpus()
    def test_lock(self):
        import hashlib
        self.assertEqual(hashlib.sha256(m.canonical(self.sets)).hexdigest(),"8dde660e8e26600467ad25d54251358639b723f02f4189d02cc3035b00fdfd64")
        self.assertEqual({k:len(v) for k,v in self.sets.items()},{"train":480,"test":160})
    def test_family_disjoint(self):
        train,test=self.sets["train"],self.sets["test"]
        self.assertTrue({r["family"] for r in train}.isdisjoint({r["family"] for r in test}))
        self.assertTrue({r["ir_sha256"] for r in train}.isdisjoint({r["ir_sha256"] for r in test}))
        self.assertEqual({sum(x[4] for x in row["x"]) for row in test},{4,5})
    def test_features_independent(self):
        raw=b"source a is Measured\nsource b is Unavailable\njoin c from a and b\nshow c\n"
        row=m.encode(raw); actual=m.check_flow(m.lower_readable(raw))
        fake=copy.deepcopy(actual);fake["outputs"][0]["source_labels"]=["Synthetic"]
        with patch.object(m,"check_flow",return_value=fake):
            alt=m.encode(raw)
        self.assertNotEqual(row["y"],alt["y"])
        self.assertEqual({k:v for k,v in row.items() if k!="y"},{k:v for k,v in alt.items() if k!="y"})
    def test_oracle_fail_closed(self):
        with self.assertRaises(ValueError):m.encode(b"source a is Unknown\nshow a\n")
    def test_baseline(self):
        rows=self.sets["test"];result=m.metrics(rows,[r["baseline"] for r in rows])
        self.assertEqual(result["all"],dict(n=160,exact=124,unavailable_positive=103,unavailable_misses=0,unavailable_false_positive=15))
        self.assertEqual(result["dead5"]["exact"],4)
    def test_no_torch_import(self):self.assertNotIn("torch",sys.modules)
    def test_admission_mismatch_before_subprocess(self):
        with patch.object(m.subprocess,"run",side_effect=AssertionError("unexpected subprocess")):
            with self.assertRaisesRegex(RuntimeError,"HOST_UUID"):m.admission("not-host","","")
    def test_admission_busy(self):
        uuid="GPU-"+"a"*8+"-"+"b"*4+"-"+"c"*4+"-"+"d"*4+"-"+"e"*12
        first=m.subprocess.CompletedProcess([],0,stdout=f"{uuid}, NVIDIA RTX PRO 6000 Blackwell, 98000\n")
        second=m.subprocess.CompletedProcess([],0,stdout=f"{uuid}, 123\n")
        with patch.object(m.socket,"gethostname",return_value="fake"),patch.dict(os.environ,{"CUDA_VISIBLE_DEVICES":uuid}),patch.object(m.subprocess,"run",side_effect=[first,second]):
            with self.assertRaisesRegex(RuntimeError,"GPU_BUSY"):m.admission("fake",uuid,"fixture-only")


class TestResidentAdmission(unittest.TestCase):
    def setUp(self):
        import hashlib,json,tempfile,time
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"manifest.json"
        self.uuid="GPU-"+"a"*8+"-"+"b"*4+"-"+"c"*4+"-"+"d"*4+"-"+"e"*12
        now=int(time.time())
        self.manifest=dict(schema="willay.graph-resident-admission/v1",host="fake",gpu_uuid=self.uuid,
                           lease_id="fixture",issued_at=now-5,expires_at=now+60,
                           residents=[dict(pid=11,process_name="llama-fixture",used_mib=2400,start_ticks=101),
                                      dict(pid=12,process_name="small-fixture",used_mib=120,start_ticks=102)])
        self.raw=json.dumps(self.manifest).encode();self.path.write_bytes(self.raw)
        self.pin=hashlib.sha256(self.raw).hexdigest()
        self.gpu=[[self.uuid,"NVIDIA RTX Blackwell","98000","63000","0","35"]]
        self.apps=[[self.uuid,"11","llama-fixture","2400"],[self.uuid,"12","small-fixture","120"]]
    def check(self,gpu=None,apps=None,ticks=None,own=None,pin=None):
        with patch.object(m.socket,"gethostname",return_value="fake"),patch.dict(os.environ,{"CUDA_VISIBLE_DEVICES":self.uuid}),patch.object(m,"smi",side_effect=[gpu or self.gpu,apps if apps is not None else self.apps]),patch.object(m,"proc_start_ticks",side_effect=(ticks or {11:101,12:102}).__getitem__):
            return m.resident_admission("fake",self.uuid,"fixture",self.path,pin or self.pin,self_pid=own)
    def test_verified_exact_residents(self):
        self.assertEqual(self.check(),98000*1024*1024)
        self.assertEqual(self.check(apps=self.apps+[[self.uuid,"99","learner","100"]],own=99),98000*1024*1024)
    def test_new_or_missing_pid(self):
        with self.assertRaisesRegex(RuntimeError,"RESIDENCY_CHANGED"):
            self.check(apps=self.apps[:1])
        with self.assertRaisesRegex(RuntimeError,"RESIDENCY_CHANGED"):
            self.check(apps=self.apps+[[self.uuid,"13","other","50"]],ticks={11:101,12:102,13:103})
    def test_process_name_memory_and_restart_drift(self):
        for row in [[self.uuid,"11","changed","2400"],[self.uuid,"11","llama-fixture","2401"]]:
            with self.subTest(row=row),self.assertRaisesRegex(RuntimeError,"RESIDENCY_CHANGED"):
                self.check(apps=[row,self.apps[1]])
        with self.assertRaisesRegex(RuntimeError,"RESIDENCY_CHANGED"):
            self.check(ticks={11:201,12:102})
    def test_health_hold(self):
        for field,value in [(3,"12287"),(4,"6"),(5,"76")]:
            gpu=copy.deepcopy(self.gpu);gpu[0][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(RuntimeError,"HEALTH_HOLD"):
                self.check(gpu=gpu)
    def test_pin_and_expiry(self):
        with self.assertRaisesRegex(RuntimeError,"PIN_MISMATCH"):self.check(pin="0"*64)
        with self.assertRaisesRegex(RuntimeError,"LEASE_MISMATCH"):
            m.load_resident_manifest(self.path,self.pin,"fake",self.uuid,"fixture",now=self.manifest["expires_at"])
    def test_own_pid_missing(self):
        with self.assertRaisesRegex(RuntimeError,"RESIDENCY_CHANGED"):self.check(own=99)
    def test_no_torch_import(self):self.assertNotIn("torch",sys.modules)


class TestExecutionHold(unittest.TestCase):
    def test_cli_rejects_unverified_lease_before_any_training(self):
        for flags in (["--execute"], ["--execute", "--worker"], ["--worker"]):
            with self.subTest(flags=flags), patch.object(sys, "argv", ["train_graph.py", *flags, "--lease", "fixture"]), patch.object(m, "startup", side_effect=AssertionError("startup")), patch.object(m, "train", side_effect=AssertionError("training")), patch.object(m.subprocess, "run", side_effect=AssertionError("subprocess")):
                with self.assertRaisesRegex(RuntimeError, "EXTERNAL_SCHEDULER_LEASE_VERIFIER_REQUIRED"):
                    m.main()
        self.assertNotIn("torch", sys.modules)

    def test_direct_training_holds_before_startup(self):
        with patch.object(m, "startup", side_effect=AssertionError("startup")):
            with self.assertRaisesRegex(RuntimeError, "EXTERNAL_SCHEDULER_LEASE_VERIFIER_REQUIRED"):
                m.train(None, None)
        self.assertNotIn("torch", sys.modules)
