import unittest
import sys
from pathlib import Path
# Explicit source-owned test import; isolated CI does not use a caller path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fractions import Fraction
from pure_core import Program,Value,unavailable,CoreError
def V(x,label="Reported"):return Value(Fraction(x),frozenset({label}))
class Tests(unittest.TestCase):
    def value(self,source,inputs=(),fuel=512,function="main"):
        r=Program(source).run(function,inputs,fuel=fuel)
        self.assertEqual(r["production_authority"],"NONE")
        self.assertFalse(r["proof_verified"])
        self.assertFalse(r["measurement_verified"])
        return r["value"]
    def test_invoice_program(self):
        r=self.value("def main(qty,price):\n total=qty*price\n if total>100:\n  return total-10\n return total",(V(3),V(40,"Measured")))
        self.assertEqual(r["data"],[110,1]);self.assertEqual(r["labels"],["Measured","Reported","Synthetic"])
    def test_exact_rational(self):
        self.assertEqual(self.value("def main():\n return 1/3+2/3")["data"],[1,1])
    def test_division_zero(self):
        r=self.value("def main():\n return 10/(1/3+2/3-1)")
        self.assertEqual(r["reason"],"DIVISION_BY_ZERO")
    def test_control_taint_false_branch(self):
        r=self.value("def main(x):\n if x>0:\n  return 2\n return 3",(V(-1,"Measured"),))
        self.assertEqual(r["labels"],["Measured","Synthetic"])
    def test_control_taint_assignment(self):
        r=self.value("def main(x):\n a=1\n if x>0:\n  a=2\n return a",(V(1),))
        self.assertEqual(r["labels"],["Reported","Synthetic"])
    def test_pure_call(self):
        r=self.value("def twice(a):\n return a*2\ndef main(x):\n return twice(x)",(V(5,"Measured"),))
        self.assertEqual(r["data"],[10,1]);self.assertIn("Measured",r["labels"])
    def test_missing(self):
        r=self.value("def main(x):\n return x+1",(unavailable("source absent"),))
        self.assertIn("Unavailable",r["labels"])
    def test_bad_condition(self):
        self.assertEqual(self.value("def main():\n if 1:\n  return 2")["reason"],"CONDITION_NOT_BOOLEAN")
    def test_missing_return(self):
        self.assertEqual(self.value("def main():\n a=1")["reason"],"NO_RETURN")
    def test_type(self):
        self.assertEqual(self.value("def main():\n return True+1")["reason"],"OPERAND_TYPE")
    def test_fuel(self):
        r=self.value("def main():\n a=1\n b=2\n return a+b",fuel=2)
        self.assertEqual(r["reason"],"FUEL_EXHAUSTED")
    def test_bounded_recursion(self):
        r=self.value("def main(x):\n return main(x+1)",(V(0),))
        self.assertIn(r["reason"],("CALL_DEPTH","FUEL_EXHAUSTED"))
    def test_arithmetic_size(self):
        n=2**200
        r=self.value("def main(x):\n return x*x",(V(n),))
        self.assertEqual(r["reason"],"NUMERIC_BOUND")
    def test_deterministic_same_input(self):
        p=Program("def main(x):\n return x+1")
        self.assertEqual(p.run("main",(V(5),)),p.run("main",(V(5),)))
        self.assertNotEqual(p.run("main",(V(5),))["receipt_sha256"],p.run("main",(V(6),))["receipt_sha256"])
    def test_reject_effects_even_if_unreachable(self):
        for s in ("def main():\n import os\n return 1","def main():\n return open(1)","def main(x):\n return x.real","def main():\n while False:\n  return 1","def main():\n if False:\n  import os\n return 1","def main():\n return 1.2","def main():\n return 'x'","def main():\n return [1]","def main():\n def nested():\n  return 1\n return 2"):
            with self.subTest(source=s): 
                with self.assertRaises(CoreError):Program(s)
    def test_source_bound(self):
        with self.assertRaises(CoreError):Program(" "*8193)
    def test_label_shape(self):
        with self.assertRaises(CoreError):Value(Fraction(1),frozenset({"Verified"}))
        with self.assertRaises(CoreError):Value(Fraction(1),frozenset({"Unavailable"}))
    def test_bad_input_budget(self):
        with self.assertRaises(CoreError):Program("def main():\n return 1").run("main",(),fuel=True)

    def test_ascii_source_and_invalid_entry(self):
        with self.assertRaises(CoreError):Program("def café():\n return 1")
        with self.assertRaises(CoreError):Program("def main():\n return 1").run([],())
    def test_arity_retains_operand_provenance(self):
        v=self.value("def f(x):\n return x\ndef main():\n return f(1,2)")
        self.assertEqual(v["reason"],"CALL_ARITY")
        self.assertEqual(v["labels"],["Synthetic","Unavailable"])
    def test_invalid_or_missing_assignment_cannot_be_ignored(self):
        for expr,reason in (("1/0","DIVISION_BY_ZERO"),("missing","UNDEFINED_NAME")):
            with self.subTest(expr=expr):
                v=self.value("def main():\n a="+expr+"\n return 2")
                self.assertIsNone(v["data"])
                self.assertEqual(v["reason"],reason)
    def test_failed_callee_assignment_propagates(self):
        v=self.value("def f():\n return 1/0\ndef main():\n ignored=f()\n return 2")
        self.assertEqual(v["reason"],"DIVISION_BY_ZERO")
    def test_fuel_exit_preserves_observed_labels(self):
        v=self.value("def main():\n if 1<2:\n  return 8\n return 4",fuel=5)
        self.assertEqual(v["reason"],"FUEL_EXHAUSTED")
        self.assertEqual(v["labels"],["Synthetic","Unavailable"])
    def test_receipt_binds_fuel_limit(self):
        p=Program("def main():\n return 1")
        a=p.run("main",(),fuel=6); b=p.run("main",(),fuel=7)
        self.assertEqual(a["value"],b["value"])
        self.assertEqual(a["steps"],b["steps"])
        self.assertEqual(a["fuel_limit"],6)
        self.assertNotEqual(a["receipt_sha256"],b["receipt_sha256"])
    def test_host_input_width_bound(self):
        with self.assertRaises(CoreError):
            Program("def main():\n return 1").run("main",(V(1),)*9)
    def test_no_return_preserves_observed_labels(self):
        v=self.value("def main():\n a=1")
        self.assertEqual(v["reason"],"NO_RETURN")
        self.assertEqual(v["labels"],["Synthetic","Unavailable"])

    def test_finite_int_cross_product_reference(self):
        from reference_oracle import compare_finite
        observed=compare_finite()
        self.assertEqual(observed["counts"],{"binary":4410,"branch":1029,"missing":630,"wrong_type":630})
        self.assertEqual(observed["cases"],6699)
        self.assertTrue(observed["negative_control_rejected"])
        self.assertEqual(observed["authority"],"NONE")

    def test_actual_checker_agrees_on_declared_output_union(self):
        from readable_flow import check_readable
        for val in (self.value("def main(x):\n return x+1",(V(5,"Measured"),)),
                    self.value("def main(x):\n return x+1",(unavailable("source absent"),)),
                    self.value("def main(x):\n if x>0:\n  return 2\n return 3",(V(-1,"Measured"),))):
            labels=val["labels"]; names=[f"label{i}" for i in range(len(labels))]
            lines=[f"source {name} is {label}" for name,label in zip(names,labels)]
            if len(names)>1:lines+=["join result from "+" and ".join(names),"show result"]
            else:lines+=["show "+names[0]]
            observed=check_readable(("\n".join(lines)+"\n").encode("ascii"))
            self.assertEqual(observed["status"],"STATIC_CHECKED_UNQUALIFIED")
            self.assertEqual(observed["outputs"][0]["source_labels"],labels)
            self.assertEqual(observed["outputs"][0]["contains_unavailable"],"Unavailable" in labels)
            self.assertFalse(observed["proof_verified"])
            self.assertFalse(observed["production_authority"])

if __name__=="__main__":unittest.main()
