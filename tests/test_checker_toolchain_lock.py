"""No-install build-toolchain lock and declared-floor review."""
import re
from importlib.metadata import distribution
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"setuptools":"84.2.1","wheel":"0.48.0","pip":"26.3","packaging":"26.4"}
PIN = re.compile(r"([a-z]+)==([0-9.]+) --hash=sha256:([a-f0-9]{64})")


class ToolchainLock(unittest.TestCase):
    def test_pins_and_installed_metadata(self):
        actual = {}
        for line in (ROOT / "build-toolchain.lock").read_text(encoding="ascii").splitlines():
            if not line or line.startswith("#"):
                continue
            match = PIN.fullmatch(line)
            self.assertIsNotNone(match, "unrecognized dependency lock line")
            name, version, digest = match.groups()
            self.assertNotIn(name, actual)
            self.assertNotEqual(digest, "0"*64)
            actual[name] = version
        self.assertEqual(actual, EXPECTED)
        for name, version in EXPECTED.items():
            self.assertEqual(distribution(name).version,version)

    def test_declared_default_dependency_closure_at_proposed_floor(self):
        # Already-present packaging dependency; this test installs nothing.
        # These are installed METADATA declarations, not actual interpreter
        # compatibility proof or external artifact/approval verification.
        from packaging.requirements import Requirement
        from packaging.specifiers import SpecifierSet
        from packaging.markers import default_environment

        for py in ("3.10","3.11","3.12","3.13","3.14"):
            env = default_environment()
            env.update(python_version=py,python_full_version=py+".0",extra="")
            for name, version in EXPECTED.items():
                d=distribution(name)
                self.assertTrue(SpecifierSet(d.metadata["Requires-Python"]).contains(py+".0"))
                for value in d.metadata.get_all("Requires-Dist") or ():
                    req = Requirement(value)
                    if req.marker is None or req.marker.evaluate(env):
                        with self.subTest(py=py,requirement=value):
                            self.assertIn(req.name,EXPECTED)
                            self.assertTrue(req.specifier.contains(EXPECTED[req.name]))


if __name__ == "__main__":
    unittest.main()
