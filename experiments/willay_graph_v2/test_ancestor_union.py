from __future__ import annotations
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import audit_ancestor_union as audit
import train_graph as v2

class TestGraphAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.report=audit.report()
    def test_frozen_baseline(self):
        r=self.report
        self.assertEqual(r["corpus_sha256"],"8dde660e8e26600467ad25d54251358639b723f02f4189d02cc3035b00fdfd64")
        self.assertEqual(r["ancestor_union"]["all"],dict(n=160,exact=160,unavailable_positive=103,unavailable_misses=0,unavailable_false_positive=0))
        self.assertEqual(r["global_union"]["all"]["exact"],124)
        self.assertEqual(r["global_union"]["dead5"]["exact"],4)
        self.assertEqual(r["global_union"]["dead5"]["unavailable_false_positive"],15)
        self.assertEqual(r["ancestor_union"]["dead5"]["exact"],40)
    def test_structure_counts(self):
        t,e=self.report["structure_counts"]["train"],self.report["structure_counts"]["test"]
        self.assertEqual((t["all"]["unique_structures"],t["all"]["unique_labeled_structures"]),(4,102))
        self.assertEqual((e["all"]["unique_structures"],e["all"]["unique_labeled_structures"]),(4,137))
        self.assertEqual(self.report["cross_split_overlap"],dict(structures=0,labeled_structures=0))
        for f in ("chain","pair"):self.assertEqual(t[f]["source_counts"],{2:120})
        for f in ("fan","diamond_dev"):self.assertEqual(t[f]["source_counts"],{3:120})
        for f in ("shared4","reordered4"):self.assertEqual(e[f]["source_counts"],{4:40})
        for f in ("dead5","wide5"):self.assertEqual(e[f]["source_counts"],{5:40})
    def test_paired_dead_unavailable(self):
        prefix=b"source a is Reported\nsource b is Unavailable\nlink dead from b\nlink live from a\n"
        dead=v2.encode(prefix+b"link page from live\nshow page\n")
        joined=v2.encode(prefix+b"join page from live and dead\nshow page\n")
        self.assertEqual(audit.ancestor_union(dead["x"],dead["a"],dead["out"]),[0,1,0,0])
        self.assertEqual(audit.ancestor_union(joined["x"],joined["a"],joined["out"]),[0,1,0,1])
        self.assertEqual(dead["baseline"],joined["baseline"])
        self.assertNotEqual(audit.fingerprint(*[dead[k] for k in ("x","a","out")]),audit.fingerprint(*[joined[k] for k in ("x","a","out")]))
    def test_paired_rename_reorder(self):
        a=v2.encode(b"source a is Reported\nsource b is Synthetic\nsource c is Unavailable\nlink A from a\njoin B from b and c\njoin X from A and B\nshow X\n")
        b=v2.encode(b"source z is Unavailable\nsource y is Synthetic\nsource x is Reported\njoin m from z and y\nlink n from x\njoin K from m and n\nshow K\n")
        for labeled in (False,True):
            self.assertEqual(audit.fingerprint(*[a[k] for k in ("x","a","out")],include_labels=labeled),
                             audit.fingerprint(*[b[k] for k in ("x","a","out")],include_labels=labeled))
        self.assertEqual(audit.ancestor_union(*[a[k] for k in ("x","a","out")]),
                         audit.ancestor_union(*[b[k] for k in ("x","a","out")]))
    def test_oracle_target_not_needed(self):
        row=v2.encode(b"source a is Reported\nsource b is Unavailable\njoin x from a and b\nshow x\n")
        with patch.object(v2,"check_flow",side_effect=AssertionError("oracle called")):
            self.assertEqual(audit.ancestor_union(row["x"],row["a"],row["out"]),[0,1,0,1])
        row["y"]=[1,0,0,0]
        self.assertEqual(audit.ancestor_union(row["x"],row["a"],row["out"]),[0,1,0,1])
    def test_cycle_and_padding_fail_closed(self):
        row=v2.encode(b"source a is Reported\nlink x from a\nlink y from x\nshow y\n")
        a=copy.deepcopy(row["a"]);a[1][0]=0;a[1][2]=1
        with self.assertRaisesRegex(ValueError,"CYCLE"):audit.ancestor_union(row["x"],a,row["out"])
        a=copy.deepcopy(row["a"]);a[1][0]=0;a[1][-1]=1
        with self.assertRaisesRegex(ValueError,"EDGE_MISSING"):audit.ancestor_union(row["x"],a,row["out"])
    def test_warmed_fingerprint_cache_rejects_invalid_numeric_aliases(self):
        from decimal import Decimal
        from fractions import Fraction
        row=v2.encode(b"source a is Reported\nlink x from a\nshow x\n")
        x,a,out=row["x"],row["a"],row["out"]
        self.assertEqual(out,1)
        valid=audit.fingerprint(x,a,out,include_labels=True)
        # Valid 0/1 integer and float representations normalize identically.
        int_x=[[int(v) for v in r] for r in x]
        int_a=[[int(v) for v in r] for r in a]
        self.assertEqual(valid,audit.fingerprint(int_x,int_a,out,include_labels=True))
        # Warm equivalent tuple keys first, then mutate to invalid types.
        for value in (True,Decimal(1),Fraction(1,1),1+0j):
            invalid=copy.deepcopy(x);invalid[0][1]=value
            with self.subTest(feature=value),self.assertRaisesRegex(ValueError,"FEATURE_SHAPE"):
                audit.fingerprint(invalid,a,out,include_labels=True)
            invalid_a=copy.deepcopy(a);invalid_a[1][0]=value
            with self.subTest(edge=value),self.assertRaisesRegex(ValueError,"FEATURE_SHAPE"):
                audit.fingerprint(x,invalid_a,out,include_labels=True)
        for invalid_out in (True,1.0,Decimal(1),Fraction(1,1),1+0j):
            with self.subTest(output=invalid_out),self.assertRaisesRegex(ValueError,"FEATURE_SHAPE"):
                audit.fingerprint(x,a,invalid_out,include_labels=True)
        for invalid_flag in (1,1.0,Decimal(1),Fraction(1,1),1+0j):
            with self.subTest(flag=invalid_flag),self.assertRaisesRegex(ValueError,"FINGERPRINT_LABEL_FLAG"):
                audit.fingerprint(x,a,out,include_labels=invalid_flag)
        invalid_false=v2.encode(b"source a is Reported\nshow a\n")
        audit.fingerprint(invalid_false["x"],invalid_false["a"],0,include_labels=False)
        for bad in (False,0.0,Decimal(0),Fraction(0,1),0j):
            with self.subTest(false_output=bad),self.assertRaisesRegex(ValueError,"FEATURE_SHAPE"):
                audit.fingerprint(invalid_false["x"],invalid_false["a"],bad,include_labels=False)
        for bad in (0,0.0,Decimal(0),Fraction(0,1),0j):
            with self.subTest(false_flag=bad),self.assertRaisesRegex(ValueError,"FINGERPRINT_LABEL_FLAG"):
                audit.fingerprint(invalid_false["x"],invalid_false["a"],0,include_labels=bad)
        self.assertEqual(valid,audit.fingerprint(x,a,out,include_labels=True))
    def test_prospective_plan_is_unexecuted_and_balanced(self):
        plan=json.loads(Path(audit.__file__).with_name("prospective_holdout_plan.json").read_text())
        self.assertEqual(plan["status"],"PROPOSED_LOCK_NOT_GENERATED_NOT_SCORED")
        cells=1
        for factor in plan["factors"].values():cells*=len(factor)
        self.assertEqual(cells,plan["cells"])
        self.assertEqual(plan["total_rows"],cells*plan["rows_per_cell"])
        self.assertNotIn(plan["seed"],(v2.TRAIN_SEED,v2.TEST_SEED,v2.MODEL_SEED))
    def test_cli_no_model(self):
        args=[sys.executable,*(["-O"] if sys.flags.optimize else []),"-B",str(Path(audit.__file__))]
        result=json.loads(subprocess.run(args,check=True,capture_output=True,text=True).stdout)
        self.assertEqual(result["status"],"CPU_REGRESSION_ONLY")
        self.assertFalse(result["learned_model_executed"]);self.assertNotIn("torch",sys.modules)
        with self.assertRaisesRegex(RuntimeError,"EXTERNAL_SCHEDULER_LEASE_VERIFIER_REQUIRED"):v2.require_scheduler_lease()
