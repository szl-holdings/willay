import unittest

from sbom import enrich


def fixture():
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.6",
        "metadata": {"component": {"type": "application", "bom-ref": "root"}},
        "components": [],
        "dependencies": [{"ref": "root", "dependsOn": []}],
    }


class Inventory(unittest.TestCase):
    files = [("foo bar.py", "a" * 64)]
    revision = "b" * 40

    def test_source_only(self):
        report = enrich(fixture(), self.revision, self.files)
        self.assertEqual(report["version"], 2)
        self.assertEqual(report["metadata"]["component"]["version"], self.revision)
        self.assertEqual(report["components"], [{
            "name": "foo bar.py", "type": "file", "bom-ref": "source:foo%20bar.py",
            "hashes": [{"alg": "SHA-256", "content": "a" * 64}],
        }])
        self.assertEqual(report["dependencies"][0]["dependsOn"], ["source:foo%20bar.py"])

    def test_keeps_scanner_dependencies(self):
        scan = fixture()
        lib = {"name": "example", "version": "1", "type": "library", "bom-ref": "pkg"}
        scan["components"].append(dict(lib))
        scan["dependencies"][0]["dependsOn"].append("pkg")
        scan["dependencies"].append({"ref": "pkg", "dependsOn": []})
        report = enrich(scan, self.revision, self.files)
        self.assertEqual(report["components"][0], lib)
        self.assertEqual(report["dependencies"], [
            {"ref": "root", "dependsOn": ["pkg", "source:foo%20bar.py"]},
            {"ref": "pkg", "dependsOn": []},
        ])

    def test_rejects_empty_inventory(self):
        with self.assertRaises(ValueError):
            enrich(fixture(), self.revision, [])

    def test_rejects_missing_root_link(self):
        with self.assertRaises(ValueError):
            enrich(dict(fixture(), dependencies=[]), self.revision, self.files)

    def test_rejects_duplicate_reference(self):
        with self.assertRaises(ValueError):
            enrich(fixture(), self.revision, self.files * 2)
