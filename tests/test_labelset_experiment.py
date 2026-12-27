import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from readable_flow import check_readable
import willay_labelset_experiment as e


class ExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train,cls.test=e.prepare()

    def test_split_and_determinism(self):
        self.assertEqual((self.train,self.test),e.prepare())
        self.assertEqual((len(self.train),len(self.test)),(480,160))
        self.assertFalse({r["structure"] for r in self.train}&{r["structure"] for r in self.test})
        self.assertFalse({i for r in self.train for i in r["ids"]}&{i for r in self.test for i in r["ids"]})
        self.assertEqual({r["group"] for r in self.test},{"diamond","skip"})

    def test_oracle_and_encoding(self):
        for r in self.train+self.test:
            x=check_readable(r["program"].encode())
            self.assertEqual(x["ir_sha256"],r["ir_sha256"])
            self.assertEqual([int(k in x["outputs"][0]["source_labels"]) for k in e.LABELS],r["target"])
            self.assertEqual(len(e.encode(r["program"])),e.MAX_TOKENS)
            self.assertFalse(x["measurement_verified"])
            self.assertFalse(x["proof_verified"])

    def test_metrics(self):
        perfect=e.score(self.test,[r["target"] for r in self.test])
        self.assertEqual(perfect["all"]["exact"],160)
        self.assertEqual(perfect["all"]["unavailable_recall"],1)
        none=e.score(self.test,[[0,0,0,0] for r in self.test])
        self.assertEqual(none["all"]["exact"],0)
        self.assertEqual(none["all"]["unavailable_missed"],none["all"]["unavailable_true"])
        self.assertEqual(none["all"]["unavailable_retained"],0)
        for g in ("diamond","skip"):
            self.assertEqual(perfect[g]["n"],80)
        with self.assertRaises(ValueError):
            e.score(self.test,[[False,0,0,0] for r in self.test])
        self.assertEqual(e.majority(self.train,self.test),e.majority(self.train,self.test))

    def test_corpus_does_not_import_torch_or_train(self):
        import builtins
        original = builtins.__import__
        def guarded(name,*args,**kwargs):
            if name == 'torch' or name.startswith('torch.'):
                raise AssertionError('torch import forbidden in CPU qualification')
            return original(name,*args,**kwargs)
        with patch('builtins.__import__',side_effect=guarded), patch.object(e,'train_cuda',side_effect=AssertionError('trainer forbidden')):
            self.assertEqual(e.corpus_report(*e.prepare())['heldout_n'],160)
        self.assertNotIn('torch',sys.modules)

    def test_admission_without_cuda(self):
        for args in [(False,"cuda:0",2**35,2**34),(True,"cpu",2**35,2**34),(True,"cuda:0",2**35,1),(True,"cuda:0",2**35,2**36)]:
            with self.assertRaises(ValueError):
                e.check_admission(*args)
        self.assertEqual(e.check_admission(True,"cuda:0",2**35,2**34),e.MAX_VRAM/2**35)

    def test_cli_rejects_without_approval_and_corpus(self):
        flags=["-O"] if not __debug__ else []
        def run(*args):
            return subprocess.run([sys.executable,*flags,"-B",str(ROOT/"willay_labelset_experiment.py"),*args],cwd=ROOT,capture_output=True,timeout=10)
        bad=run("--train-cuda")
        self.assertNotEqual(bad.returncode,0)
        self.assertEqual(json.loads(bad.stdout)["status"],"HOLD")
        good=run("--corpus-only")
        self.assertEqual(good.returncode,0)
        data=json.loads(good.stdout)
        self.assertEqual(data["status"],"CORPUS_ONLY_NO_MODEL")
        self.assertNotIn("trained",data)
        self.assertFalse(data["production_authority"])

if __name__=="__main__":
    unittest.main()
