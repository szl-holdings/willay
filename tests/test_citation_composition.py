import dataclasses
import hashlib
import json
import math
import unittest

from citation_flow import Document, Span, Group
from citation_composition import describe_citations, SCHEMA


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"abcd"
        self.doc = Document("doc", sha(self.raw), self.raw)

    def spans(self, labels):
        return tuple(Span("s"+str(i), "doc", self.doc.revision, i, i+1,
                          sha(self.raw[i:i+1]), label)
                     for i,label in enumerate(labels))

    def comp(self, labels, groups=(), outputs=("s0",)):
        return describe_citations((self.doc,), self.spans(labels), groups, outputs)

    def check_flags(self, result):
        for flag in ("measurement_verified","proof_verified","production_authority"):
            self.assertIs(result[flag], False)

    def test_zero_bit_not_confidence(self):
        v=self.comp(("Reported","Reported"), (Group("g",("s0","s1")),), ("g",))
        row=v["outputs"][0]
        self.assertEqual(row["shannon_bits"],0)
        self.assertEqual(row["unique_source_count"],2)
        self.assertEqual(row["declared_label_counts"],
            {"Measured":0,"Reported":2,"Synthetic":0,"Unavailable":0})
        self.check_flags(v)

    def test_one_bit(self):
        v=self.comp(("Measured","Synthetic"), (Group("g",("s0","s1")),), ("g",))
        self.assertEqual(v["outputs"][0]["shannon_bits"],1)
        self.assertEqual(v["status"],"STATIC_CHECKED_UNQUALIFIED")
        self.check_flags(v)

    def test_two_bits_and_unavailable_retained(self):
        v=self.comp(("Measured","Unavailable","Reported","Synthetic"),
            (Group("g",("s0","s1","s2","s3")),), ("g",))
        row=v["outputs"][0]
        self.assertEqual(v["status"],"HOLD")
        self.assertEqual(v["reason"],"UNAVAILABLE_SUPPORT")
        self.assertEqual(row["status"],"HOLD")
        self.assertEqual(row["unique_source_count"],4)
        self.assertEqual(row["shannon_bits"],2)
        self.assertTrue(row["contains_unavailable"])
        self.assertTrue(all(x==1 for x in row["declared_label_counts"].values()))
        self.check_flags(v)

    def test_zero_bits_can_be_hold(self):
        v=self.comp(("Unavailable",))
        self.assertEqual(v["status"],"HOLD")
        self.assertEqual(v["outputs"][0]["shannon_bits"],0)
        self.assertEqual(v["outputs"][0]["declared_label_counts"]["Unavailable"],1)
        self.check_flags(v)

    def test_shared_paths_not_counted(self):
        flat=self.comp(("Reported","Synthetic"), (Group("g",("s0","s1")),), ("g",))
        shared=self.comp(("Reported","Synthetic"),
            (Group("p",("s0","s1")),Group("q",("p","s0")),Group("g",("p","q"))),("g",))
        self.assertEqual(flat["outputs"],shared["outputs"])
        self.assertNotEqual(flat["citation_binding_sha256"], shared["citation_binding_sha256"])
        self.assertNotEqual(flat["report_sha256"], shared["report_sha256"])

    def test_citation_identity_count_not_independent_origins(self):
        labels=("Reported","Unavailable")
        flat=self.comp(labels,(Group("g",("s0","s1")),),("g",))
        shared=self.comp(labels,
            (Group("p",("s0","s1")),Group("q",("p","s0")),Group("g",("p","q"))),("g",))
        self.assertEqual(flat["outputs"],shared["outputs"])
        row=flat["outputs"][0]
        self.assertEqual(row["unique_source_count"],2)
        self.assertEqual(row["shannon_bits"],1.0)
        self.assertEqual(row["declared_label_counts"],
            {"Measured":0,"Reported":1,"Synthetic":0,"Unavailable":1})

        # Identical bytes and revision, distinct caller-declared document ID.
        # These are distinct citation identities, not proof of distinct origins.
        mirror=dataclasses.replace(self.doc,id="mirror")
        spans=self.spans(labels)
        mirrored=dataclasses.replace(spans[0],id="s2",document="mirror")
        v=describe_citations((self.doc,mirror),spans+(mirrored,),
            (Group("g",("s0","s1","s2")),),("g",))
        row=v["outputs"][0]
        self.assertEqual(row["unique_source_count"],3)
        self.assertEqual(row["declared_label_counts"],
            {"Measured":0,"Reported":2,"Synthetic":0,"Unavailable":1})
        self.assertAlmostEqual(row["shannon_bits"],0.918295834054,places=12)
        self.assertNotEqual(v["citation_binding_sha256"],flat["citation_binding_sha256"])
        for result in (flat,shared,v):
            self.assertEqual(result["status"],"HOLD")
            self.assertEqual(result["reason"],"UNAVAILABLE_SUPPORT")
            self.assertEqual(result["outputs"][0]["status"],"HOLD")
            self.assertTrue(result["outputs"][0]["contains_unavailable"])
            self.check_flags(result)

    def test_missing_invalid_no_numeric(self):
        for v in (self.comp(("Reported",),outputs=("missing",)),
                  self.comp(("invalid",)),
                  describe_citations((self.doc,), (dataclasses.replace(
                      self.spans(("Reported",))[0],sha256="0"*64),),(),("s0",))):
            self.assertEqual(v["status"],"HOLD")
            self.assertEqual(v["outputs"],[])
            self.assertIsNone(v["citation_binding_sha256"])
            self.assertNotIn("report_sha256",v)
            self.check_flags(v)

    def test_fraction_and_exact_histogram(self):
        v=self.comp(("Reported","Reported","Measured"),(Group("g",("s0","s1","s2")),),("g",))
        row=v["outputs"][0]
        self.assertEqual(row["unique_source_count"],3)
        self.assertEqual(row["declared_label_counts"],
                         {"Measured":1,"Reported":2,"Synthetic":0,"Unavailable":0})
        expected=-(1/3)*math.log2(1/3)-(2/3)*math.log2(2/3)
        self.assertAlmostEqual(row["shannon_bits"],expected,places=12)

    def test_digest_and_output_order(self):
        v=self.comp(("Reported","Measured"),outputs=("s1","s0"))
        self.assertEqual([row["id"] for row in v["outputs"]],["s0","s1"])
        self.assertEqual(v,self.comp(("Reported","Measured"),outputs=("s1","s0")))
        digest=v.pop("report_sha256")
        raw=json.dumps(v,sort_keys=True,separators=(",",":"),
                       ensure_ascii=True,allow_nan=False).encode("ascii")
        self.assertEqual(digest,sha(SCHEMA.encode("ascii")+b"\0"+raw))
        self.assertNotIn("abcd",str(v))

if __name__=="__main__":
    unittest.main()
