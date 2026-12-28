"""Offline evidence and output-admission tests."""
from pathlib import Path
import importlib.util
import hashlib
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("stage_checker_candidate",
    Path(__file__).resolve().parents[1]/"tools"/"stage_checker_candidate.py")
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.a=self.root/"normal.log"
        self.b=self.root/"optimized.log"
        self.data=b"synthetic wheel bytes"
        self.hash=hashlib.sha256(self.data).hexdigest()
        self.log(self.a,self.hash)
        self.log(self.b,self.hash)
        self.output=self.root/"output"
    def log(self,path,digest):
        path.write_text(f"checked {s.WHEEL} sha256={digest} source={s.SOURCE} python=3.12.16 platform=linux tools={{'pip': '26.3'}}\n")
    def test_distinct_or_duplicate_test_results_fail(self):
        self.log(self.b,"a"*64)
        with self.assertRaisesRegex(ValueError,"TEST_ARTIFACT_MISMATCH"):
            s.matching_digest(self.a,self.b)
        self.b.write_text(self.a.read_text()*2)
        with self.assertRaisesRegex(ValueError,"TEST_EVIDENCE_UNBOUND"):
            s.matching_digest(self.a,self.b)
    def test_invalid_source_evidence_fails(self):
        self.b.write_text(self.a.read_text().replace(s.SOURCE,"d"*40))
        with self.assertRaisesRegex(ValueError,"TEST_EVIDENCE_UNBOUND"):
            s.matching_digest(self.a,self.b)
    def build_fixture(self,content):
        def build(argv,**kwargs):
            (Path(argv[argv.index("-w")+1])/s.WHEEL).write_bytes(content)
        return build
    def test_stage_only_exact_tested_wheel(self):
        with patch.object(s.subprocess,"run",side_effect=self.build_fixture(self.data)):
            result=s.stage_candidate(self.a,self.b,"c"*40,self.output)
        self.assertEqual(result["sha256"],self.hash)
        self.assertEqual(result["execution_authority"],"NONE")
        self.assertEqual(result["status"],"REVIEW_CANDIDATE")
        self.assertEqual((self.output/s.WHEEL).read_bytes(),self.data)
        self.assertEqual(result["packaging_checkout_revision"],"c"*40)
    def test_staged_byte_change_produces_no_output(self):
        with patch.object(s.subprocess,"run",side_effect=self.build_fixture(b"other")):
            with self.assertRaisesRegex(ValueError,"CANDIDATE_DIFFERS_FROM_TESTED_WHEEL"):
                s.stage_candidate(self.a,self.b,"c"*40,self.output)
        self.assertFalse(self.output.exists())
    def test_bad_checkout_and_existing_output_refused_before_build(self):
        with patch.object(s.subprocess,"run",side_effect=AssertionError("build called")):
            with self.assertRaisesRegex(ValueError,"CHECKOUT_ID_INVALID"):
                s.stage_candidate(self.a,self.b,"invalid",self.output)
            self.output.mkdir()
            with self.assertRaisesRegex(ValueError,"OUTPUT_ALREADY_EXISTS"):
                s.stage_candidate(self.a,self.b,"c"*40,self.output)

if __name__=="__main__":
    unittest.main()
