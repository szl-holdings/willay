import itertools
import unittest
from semantic_dsl import *

HOLDOUT = "a=emit[K3]();b=drop[K3](a);c=emit[K5](a);d=pass(b,c);e=pass(d);f=pass(b);query e"
CONTROL = "a=emit[K5]();b=drop[K3](a);c=emit[K3]();d=pass(b,c);e=pass(d);f=pass(a,c);query e"
EMPTY = "a=pass();b=drop[K3](a);c=swap[K1>K2](b);d=pass(c);query d"


class Semantics(unittest.TestCase):
    def test_matched_fixture(self):
        self.assertEqual(node_oracle(HOLDOUT), ("K3","K5"))
        self.assertEqual(path_oracle(HOLDOUT), ("K3","K5"))
        self.assertEqual(all_path_shortcut(HOLDOUT), ("K5",))
        self.assertEqual(node_oracle(CONTROL), path_oracle(CONTROL))
        self.assertEqual(all_path_shortcut(CONTROL), ("K3","K5"))
        h, c = profile(HOLDOUT), profile(CONTROL)
        self.assertTrue(h.pop("rejoins_query"))
        self.assertFalse(c.pop("rejoins_query"))
        self.assertFalse(h.pop("multitree"))
        self.assertTrue(c.pop("multitree"))
        self.assertEqual(h, c)
        self.assertEqual((h["nodes"], h["edges"], h["ancestors"], h["longest_path"], h["max_in"], h["max_out"]), (6,6,5,3,2,2))

    def test_roots_and_swaps(self):
        for source, expected in [(EMPTY, ()),
                ("a=emit[K1]();b=swap[K1>K2](a);c=emit[K3]();d=pass(b,c);query d", ("K2","K3")),
                ("a=emit[K1]();b=swap[K1>K1](a);c=pass();d=pass(b,c);query d", ("K1",)),
                ("a=emit[K1]();b=swap[K1>K2](a);c=pass(a);d=pass(b,c);query d", ("K1","K2"))]:
            self.assertEqual(node_oracle(source), expected)
            self.assertEqual(path_oracle(source), expected)
        self.assertEqual(all_path_shortcut(source), ())

    def test_query_emit_and_dead_emit(self):
        source = "a=emit[K3]();b=drop[K3](a);c=emit[K5]();d=emit[K9](b);query d"
        for oracle in (node_oracle, path_oracle, all_path_shortcut):
            self.assertEqual(oracle(source), ("K9",))

    def test_forward_reference_parser(self):
        nodes, query = parse("d=pass(b,c);b=pass(a);c=pass();a=emit[K1]();query d")
        self.assertEqual(nodes["d"].parents, ("b","c"))
        self.assertEqual(query, "d")

    def test_row_id_and_not_run_bounds(self):
        for bad in ["", "a"*129, "é", "a b", "a\n", 1, True]:
            with self.assertRaises(ValueError):
                score([dict(id=bad,program=EMPTY)], [dict(id=bad,status="not_run",raw="")])
        gold = [dict(id="a",program=EMPTY)]
        for bad in ["[]", " ", "\n", None]:
            with self.assertRaises(ValueError):
                score(gold,[dict(id="a",status="not_run",raw=bad)])
        self.assertEqual(score(gold,[dict(id="a",status="not_run",raw="")])["exact_set"],0)
        self.assertEqual(score([dict(id="x"*128,program=EMPTY)],[dict(id="x"*128,status="ok",raw="[]")])["exact_set"],1)

    def test_reordering(self):
        self.assertEqual(node_oracle("d=pass(b,c);c=emit[K3]();b=swap[K1>K2](a);a=emit[K1]();query d"), ("K2","K3"))

    def test_bounded_exhaustive_operations(self):
        ops = ["pass","emit[K1]","emit[K2]","drop[K1]","swap[K1>K2]","swap[K2>K1]"]
        for a,b,c,d in itertools.product(ops, repeat=4):
            for refs in [("a","a","b,c"),("a","","b,c")]:
                source = f"a={a}();b={b}({refs[0]});c={c}({refs[1]});d={d}({refs[2]});query d"
                self.assertEqual(node_oracle(source), path_oracle(source), source)
                if refs[1] == "":
                    self.assertEqual(node_oracle(source), all_path_shortcut(source), source)

    def test_invalid(self):
        for source in [EMPTY.replace("pass()", "pass(d)"), EMPTY.replace("swap[K1>K2]", "swap[K0>K2]"),
                       EMPTY.replace("d=pass(c)", "a=pass(c)"), EMPTY.replace("pass(c)", "pass(c,c)"),
                       EMPTY.replace("pass(c)", "pass(unknown)"), EMPTY+";query a", EMPTY.replace("query d","query z"),
                       EMPTY+" "*4096, EMPTY.replace("a=pass()", "a=drop[K13]()")]:
            with self.subTest(source=source[:80]), self.assertRaises(ValueError):
                parse(source)

    def test_scoring_and_conservation(self):
        gold = [{"id":"a","program":EMPTY},{"id":"b","program":HOLDOUT}]
        p = [{"id":"a","status":"timeout","raw":"[]"},{"id":"b","status":"ok","raw":'["K5","K3"]'}]
        result = score(gold,p)
        self.assertEqual((result["denominator"],result["exact_set"],result["exact_string"]), (2,1,0))
        self.assertEqual(result["rows"][0]["raw"], "[]")
        for rows in [p[:1], p+p[:1], [p[0],dict(p[1],id="z")], [p[0],dict(p[1],raw="bad")]]:
            with self.assertRaises(ValueError):
                score(gold,rows)

    def test_statuses(self):
        gold = [{"id":"a","program":EMPTY}]
        for status,raw in [("empty_output",""),("parse_error","null"),("truncated","[]"),("refused","[]"),
                           ("timeout","[]"),("error","[]"),("not_run","")]:
            self.assertEqual(score(gold,[dict(id="a",status=status,raw=raw)])["exact_set"],0)
        self.assertEqual(score(gold,[dict(id="a",status="ok",raw="[]\n")])["exact_string"],1)
        for raw in ['["K1","K1"]','["K13"]','[true]','{}','[] output','NaN']:
            self.assertEqual(parse_prediction(raw), ("parse_error",None))


if __name__ == "__main__":
    unittest.main()
