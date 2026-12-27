import dataclasses
import hashlib
import json
import unittest
from citation_flow import Document, Span, Group, lower_citations, MAX_DOCUMENTS, MAX_DOCUMENT_BYTES, MAX_BINDING_BYTES, BINDING_SCHEMA
from evidence_flow import MAX_INPUTS, MAX_NODES, MAX_FANIN

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

class CitationTests(unittest.TestCase):
    def setUp(self):
        raw = "alpha βeta gamma".encode("utf-8")
        self.doc = Document("doc", sha(raw), raw)
        self.a = Span("a", "doc", self.doc.revision, 0, 5, sha(raw[:5]), "Reported")
        self.b = Span("b", "doc", self.doc.revision, 6, 11, sha(raw[6:11]), "Synthetic")

    def runflow(self, spans=None, groups=(), outputs=("a",), documents=None):
        return lower_citations((self.doc,) if documents is None else documents,
            (self.a,self.b) if spans is None else spans, groups, outputs)

    def hold(self, result, reason):
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], reason)
        for key in ("measurement_verified", "proof_verified", "production_authority"):
            self.assertIs(result[key], False)

    def test_shared_and_deterministic(self):
        groups = (Group("g", ("a","b")), Group("h", ("g","a")),
            Group("root", ("g","h")))
        v = self.runflow(groups=groups, outputs=("root",))
        self.assertEqual(v["status"], "STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(v["outputs"][0]["source_labels"], ["Reported","Synthetic"])
        ids = v["outputs"][0]["source_ids"]
        self.assertEqual(len(ids), 2)
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(v, self.runflow(groups=groups, outputs=("root",)))
        self.assertEqual(self.runflow(groups=(Group("g", ("a","b")),),
            outputs=("g",))["outputs"][0]["source_ids"], ids)

    def test_all_declared_labels_no_upgrade(self):
        for label in ("Reported","Synthetic","Measured","Unavailable"):
            with self.subTest(label=label):
                span = dataclasses.replace(self.a,label=label)
                v = self.runflow(spans=(span,),groups=(Group("g",("a",)),),outputs=("g",))
                self.assertEqual(v["outputs"][0]["source_labels"], [label])
                self.assertEqual(v["status"], "HOLD" if label=="Unavailable" else "STATIC_CHECKED_UNQUALIFIED")
                self.assertEqual(v["outputs"][0]["contains_unavailable"], label=="Unavailable")
                for key in ("measurement_verified","proof_verified","production_authority"):
                    self.assertIs(v[key],False)

    def test_missing_support(self):
        for groups, outputs in [((),("missing",)),((Group("g",("future",)),),("g",)),
                                ((Group("g",("g",)),),("g",))]:
            self.hold(self.runflow(groups=groups,outputs=outputs),"MISSING_SUPPORT")
        self.hold(self.runflow(groups=(Group("g",()),),outputs=("g",)),"INVALID_BOUND")

    def test_direct_duplicate_edges_and_citations(self):
        self.hold(self.runflow(groups=(Group("g",("a","a")),),outputs=("g",)),"DUPLICATE_EDGE")
        self.hold(self.runflow(outputs=("a","a")),"DUPLICATE_OUTPUT")
        self.hold(self.runflow(spans=(self.a,dataclasses.replace(self.a,id="a2",
            label="Measured"))),"DUPLICATE_SPAN_IDENTITY")

    def test_stale_and_mismatch(self):
        self.hold(self.runflow(spans=(dataclasses.replace(self.a,revision="0"*64),)),
            "STALE_REVISION")
        self.hold(self.runflow(spans=(dataclasses.replace(self.a,sha256="0"*64),)),
            "SPAN_MISMATCH")
        self.hold(self.runflow(documents=(dataclasses.replace(self.doc,raw=b"changed"),)),
            "REVISION_MISMATCH")
        self.hold(self.runflow(spans=(dataclasses.replace(self.a,document="missing"),)),
            "MISSING_DOCUMENT")

    def test_utf8_and_interval(self):
        self.hold(self.runflow(spans=(dataclasses.replace(self.b,start=7,
            sha256=sha(self.doc.raw[7:11])),),outputs=("b",)),"INVALID_UTF8")
        for value in (True,-1,5,99):
            self.hold(self.runflow(spans=(dataclasses.replace(self.a,start=value),)),
                "INVALID_INTERVAL")
        raw=b"\xff"
        self.hold(self.runflow(documents=(Document("doc",sha(raw),raw),)),"INVALID_UTF8")

    def test_shape_and_bounds(self):
        for kwargs in ({"documents":()}, {"documents":(self.doc,)*(MAX_DOCUMENTS+1)},
                       {"spans":(self.a,)*(MAX_INPUTS+1)},
                       {"groups":(Group("g",("a",)),)*(MAX_NODES+1)},
                       {"groups":(Group("g",("a",)*(MAX_FANIN+1)),)},
                       {"outputs":()}):
            self.hold(self.runflow(**kwargs),"INVALID_BOUND")
        raw=b"x"*(MAX_DOCUMENT_BYTES+1)
        self.hold(self.runflow(documents=(Document("doc",sha(raw),raw),)),"INVALID_DOCUMENT_SIZE")
        raw=b"x"*MAX_DOCUMENT_BYTES
        docs=tuple(Document("d"+str(i),sha(raw),raw) for i in range(5))
        self.hold(self.runflow(documents=docs),"DOCUMENT_BUDGET")

    def test_full_cardinality_positive(self):
        raw = b"x" * MAX_INPUTS
        doc = Document("doc", sha(raw), raw)
        spans = tuple(Span("s"+str(i), "doc", doc.revision, i, i+1,
                           sha(b"x"), "Reported") for i in range(MAX_INPUTS))
        groups = tuple(Group("g"+str(i), ("s"+str(i % MAX_INPUTS),))
                       for i in range(MAX_NODES))
        groups = groups[:-1] + (Group("g255",tuple("g"+str(i) for i in range(MAX_FANIN))),)
        v = self.runflow(spans=spans, groups=groups,
            outputs=tuple("g"+str(i) for i in range(128,256)),
            documents=(doc,))
        self.assertEqual(v["status"],"STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(len(v["outputs"]),128)
        self.assertEqual(len(v["outputs"][-1]["source_ids"]),MAX_FANIN)

    def test_output_binding_differs_from_label_graph(self):
        r1=self.runflow(spans=(self.a,))
        alt=dataclasses.replace(self.a,start=11,end=17,sha256=sha(self.doc.raw[11:17]))
        r2=self.runflow(spans=(alt,))
        self.assertEqual(r1["status"],"STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(r2["status"],"STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(r1["ir_sha256"],r2["ir_sha256"])
        self.assertNotEqual(r1["binding_sha256"],r2["binding_sha256"])

    def test_binding_binds_label_and_leaf_association(self):
        groups=(Group("g",("a","b")),)
        before=self.runflow(groups=groups,outputs=("g",))
        swapped=(dataclasses.replace(self.b,id="a",label="Reported"),
                 dataclasses.replace(self.a,id="b",label="Synthetic"))
        after=self.runflow(spans=swapped,groups=groups,outputs=("g",))
        self.assertEqual(before["ir_sha256"],after["ir_sha256"])
        self.assertEqual(before["outputs"],after["outputs"])
        self.assertNotEqual(before["binding_sha256"],after["binding_sha256"])
        self.assertEqual(before["binding_schema"],BINDING_SCHEMA)
        self.assertNotEqual(before["selected_source_declarations"],
                            after["selected_source_declarations"])
        obj={"schema":BINDING_SCHEMA,"ir_sha256":before["ir_sha256"],
             "outputs":before["outputs"],
             "selected_source_declarations":before["selected_source_declarations"]}
        canonical=json.dumps(obj,sort_keys=True,separators=(",",":"),
                             ensure_ascii=True,allow_nan=False).encode("ascii")
        self.assertEqual(before["binding_sha256"],
            sha(BINDING_SCHEMA.encode("ascii")+b"\0"+canonical))

    def test_unselected_byte_binding_is_not_committed(self):
        before=self.runflow()
        changed=dataclasses.replace(self.b,start=11,end=17,sha256=sha(self.doc.raw[11:17]))
        after=self.runflow(spans=(self.a,changed))
        self.assertEqual(before,after)
        self.assertEqual(len(before["selected_source_declarations"]),1)

    def test_worst_case_output_budget(self):
        raw=b"x"*128
        doc=Document("doc",sha(raw),raw)
        spans=tuple(Span("s"+str(i),"doc",doc.revision,i,i+1,sha(b"x"),"Reported")
                    for i in range(128))
        parents=tuple(Group("p"+str(i),tuple("s"+str(j) for j in range(i*32,(i+1)*32)))
                      for i in range(4))
        groups=parents+(Group("root",tuple("p"+str(i) for i in range(4))),)+tuple(
            Group("out"+str(i),("root",)) for i in range(128))
        v=self.runflow(spans=spans,groups=groups,
             outputs=tuple("out"+str(i) for i in range(128)),documents=(doc,))
        self.assertEqual(v["status"],"STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(sum(len(o["source_ids"]) for o in v["outputs"]),16384)
        self.assertEqual(len(v["selected_source_declarations"]),128)
        size=len(json.dumps(v,sort_keys=True,separators=(",",":")).encode("ascii"))
        self.assertLessEqual(size,MAX_BINDING_BYTES)
        print("synthetic maximum source memberships=16384; canonical result bytes="+str(size))

    def test_no_summary_leaf_or_unavailable_mask(self):
        span=dataclasses.replace(self.b,label="Unavailable")
        v=self.runflow(spans=(self.a,span), groups=(Group("summary",("a","b")),),
                       outputs=("summary",))
        self.hold(v,"UNAVAILABLE_SUPPORT")
        self.assertEqual(len(v["outputs"][0]["source_ids"]),2)
        self.assertEqual(v["outputs"][0]["source_labels"],["Reported","Unavailable"])
        self.assertNotIn("summary",v["outputs"][0]["source_ids"])
        self.assertNotIn("alpha",str(v))

if __name__ == "__main__":
    unittest.main()
