"""Offline wheel test; only preinstalled packaging tools and synthetic declarations."""
import base64
import csv
from email.parser import BytesParser
import hashlib
from importlib.metadata import version
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PIN = {
    "readable_flow.py":"6a3126af2fd8f59229a7a843ea4f96970002a21be40932bac0aab2eb5659f31f",
    "evidence_flow.py":"e98c40729c575317cbd4a04c68e15bf6e7646d068bb5a042a4e8b3eef7cec16c",
}
PINNED_SOURCE = "560dc7538e4b11e4f27b1ec071fb36db28cc6628"
TOOLS = {"setuptools":"84.2.1","wheel":"0.48.0","pip":"26.3","packaging":"26.4"}
VERSION = "0.1.0+g560dc7538e4b"
DIST_INFO = "szl_willay_evidence-" + VERSION + ".dist-info/"
LICENSE_SHA = "d0c8031b35d5f1946f68d250f6084a8b1f3ecca253420f02495a0ca2e44b853b"
NOTICE_SHA = "6a94ef5b18bea71f4908208571cf921418cde8ad16adacf55fe321872fbf4ac5"
MEMBERS = set(PIN) | {DIST_INFO + name for name in
                      ("licenses/LICENSE","licenses/NOTICE","METADATA","WHEEL","top_level.txt","RECORD")}


class CheckerDistribution(unittest.TestCase):
    def test_exact_isolated_wheel(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            for name, expected in TOOLS.items():
                self.assertEqual(version(name),expected, f"unqualified installed {name}")
            # Explicit environment, no index/config/cache, no credentials or
            # inherited build hooks. HOME/PATH only support the local tools.
            home=root/"home"
            home.mkdir()
            env={"PATH":os.defpath,"HOME":str(home),"PIP_NO_INDEX":"1",
                 "PIP_CONFIG_FILE":os.devnull,"PIP_NO_CACHE_DIR":"1",
                 "PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1",
                 "SOURCE_DATE_EPOCH":"1798416000", "TEMP":str(root), "TMP":str(root)}
            if os.name == "nt":
                env.update(SYSTEMROOT=os.environ["SYSTEMROOT"], USERPROFILE=str(home))
            built=[]
            for index in (1,2):
                source=root/f"src{index}"
                source.mkdir()
                for filename in (*PIN,"pyproject.toml","CHECKER_PACKAGE.md","LICENSE","NOTICE"):
                    (source/filename).write_bytes((ROOT/filename).read_bytes())
                artifacts=root/f"dist{index}"
                subprocess.run([sys.executable,"-I","-m","pip","wheel","--no-index","--no-deps",
                                "--no-build-isolation","-w",str(artifacts),str(source)],
                               cwd=root,check=True,env=env,timeout=90)
                wheels=list(artifacts.glob("*.whl"))
                self.assertEqual(len(wheels),1)
                self.assertEqual(wheels[0].name,f"szl_willay_evidence-{VERSION}-py3-none-any.whl")
                built.append(wheels[0])
            wheel=built[0]
            first = hashlib.sha256(wheel.read_bytes()).hexdigest()
            self.assertEqual(first, hashlib.sha256(built[1].read_bytes()).hexdigest(),
                             "clean rebuild differs")
            installed=root/"installed"
            with zipfile.ZipFile(wheel) as z:
                members=z.namelist()
                self.assertEqual(len(members),len(MEMBERS),"duplicate or unexpected ZIP member")
                self.assertEqual(set(members),MEMBERS)
                for filename,digest in PIN.items():
                    self.assertEqual(hashlib.sha256(z.read(filename)).hexdigest(),digest)
                self.assertEqual(hashlib.sha256(z.read(DIST_INFO+"licenses/LICENSE")).hexdigest(),LICENSE_SHA)
                self.assertEqual(z.read(DIST_INFO+"licenses/LICENSE"),(ROOT/"LICENSE").read_bytes())
                self.assertEqual(hashlib.sha256(z.read(DIST_INFO+"licenses/NOTICE")).hexdigest(),NOTICE_SHA)
                self.assertEqual(z.read(DIST_INFO+"licenses/NOTICE"),(ROOT/"NOTICE").read_bytes())
                metadata=BytesParser().parsebytes(z.read(DIST_INFO+"METADATA"))
                for key,value in {"Name":"szl-willay-evidence","Version":VERSION,
                                  "Requires-Python":">=3.10","License-Expression":"Apache-2.0",
                                  "Metadata-Version":"2.4"}.items():
                    self.assertEqual(metadata.get_all(key),[value])
                self.assertEqual(metadata.get_all("License-File"), ["LICENSE", "NOTICE"])
                self.assertIsNone(metadata.get_all("Requires-Dist"))
                self.assertEqual(set(metadata.get_all("Project-URL")),{
                    "Source, https://github.com/szl-holdings/willay/tree/"+PINNED_SOURCE,
                    "Readable, https://github.com/szl-holdings/willay/blob/"+PINNED_SOURCE+"/readable_flow.py",
                    "Evidence, https://github.com/szl-holdings/willay/blob/"+PINNED_SOURCE+"/evidence_flow.py",
                })
                wheel_metadata=BytesParser().parsebytes(z.read(DIST_INFO+"WHEEL"))
                for key,value in {"Wheel-Version":"1.0","Generator":"setuptools (84.2.1)",
                                  "Root-Is-Purelib":"true","Tag":"py3-none-any"}.items():
                    self.assertEqual(wheel_metadata.get_all(key),[value])
                self.assertEqual(z.read(DIST_INFO+"top_level.txt").decode().splitlines(),sorted(
                    Path(name).stem for name in PIN))
                record= list(csv.reader(io.StringIO(z.read(DIST_INFO+"RECORD").decode(),newline="")))
                self.assertTrue(all(len(row)==3 for row in record))
                self.assertEqual(len(record),len(MEMBERS))
                self.assertEqual({row[0] for row in record},MEMBERS)
                for path,digest,size in record:
                    if path==DIST_INFO+"RECORD":
                        self.assertEqual((digest,size),("",""))
                    else:
                        contents=z.read(path)
                        expected="sha256="+base64.urlsafe_b64encode(hashlib.sha256(contents).digest()).decode().rstrip("=")
                        self.assertEqual((digest,size),(expected,str(len(contents))))
            subprocess.run([sys.executable,"-I","-m","pip","install","--no-index","--no-deps",
                            "--no-compile","--target",str(installed),str(wheel)],
                           cwd=root,check=True,env=env,timeout=90)
            code=r"""
import hashlib, pathlib, sys
sys.path.insert(0,sys.argv[1])
import readable_flow, evidence_flow
target=pathlib.Path(sys.argv[1]).resolve()
def check(condition):
    if not condition:
        raise RuntimeError("checker artifact or synthetic result mismatch")
for module in (readable_flow,evidence_flow):
    path=pathlib.Path(module.__file__).resolve()
    check(path.parent==target)
    check(hashlib.sha256(path.read_bytes()).hexdigest()=={
        "readable_flow":"6a3126af2fd8f59229a7a843ea4f96970002a21be40932bac0aab2eb5659f31f",
        "evidence_flow":"e98c40729c575317cbd4a04c68e15bf6e7646d068bb5a042a4e8b3eef7cec16c",
    }[module.__name__])
source=b"source demo is Synthetic\nsource missing is Unavailable\njoin result from demo and missing\nshow result"
result=readable_flow.check_readable(source)
check(result["status"]=="STATIC_CHECKED_UNQUALIFIED")
check(result["ir_sha256"]=="3ffa657e52739e410cca679648416351943c1e5ce25983f6fe2250993cbfea6f")
check(result["outputs"]==[{"id":"result","source_labels":["Synthetic","Unavailable"],"contains_unavailable":True}])
for sample in (b"bad",b"source x is Unknown\nshow x",b"a"*65537):
    rejected=readable_flow.check_readable(sample)
    check(rejected["status"]=="HOLD")
    check(not rejected["production_authority"])
check(not any(result[k] for k in ("measurement_verified","proof_verified","production_authority")))
check("torch" not in sys.modules and "transformers" not in sys.modules)
"""
            for mode in ([],["-O"]):
                subprocess.run([sys.executable,"-I","-B",*mode,"-c",code,str(installed)],
                               cwd=root,check=True,env=env,timeout=30)
            print(f"checked {wheel.name} sha256={first} source={PINNED_SOURCE} "
                  f"python={sys.version.split()[0]} platform={sys.platform} tools={TOOLS}")


if __name__ == "__main__":
    unittest.main()
