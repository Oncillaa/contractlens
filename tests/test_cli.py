import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from contractlens.__main__ import load, MAX_SIZE
from contractlens import InputError

ROOT = Path(__file__).resolve().parents[1]
A, B = (str(ROOT / "examples" / f"catalog-v{n}.json") for n in (1, 2))


def run(*args):
    return subprocess.run([sys.executable, "-m", "contractlens", *args], cwd=ROOT, capture_output=True,
                          text=True, encoding="utf-8", check=False)


class Cli(unittest.TestCase):
    def test_golden_text(self):
        r=run(A,B)
        self.assertEqual(r.returncode,1)
        self.assertEqual(r.stdout,(ROOT/"examples/report.txt").read_text(encoding="utf-8"))

    def test_valid_json_no_gate(self):
        r=run(A,B,"--format","json","--fail-on","never")
        self.assertEqual(r.returncode,0)
        data=json.loads(r.stdout)
        self.assertEqual(data["summary"],{"breaking":2,"review":1,"info":0})
        self.assertEqual(data["report_version"],1)

    def test_identical_and_noisy_review_gate(self):
        r=run(A,A,"--fail-on","review")
        self.assertEqual(r.returncode,0)
        self.assertIn("not a compatibility proof",r.stdout)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"other.json"
            d=json.loads(Path(A).read_text())
            d["paths"]["/items"]["get"]["responses"]["429"]={"description":"Rate limit"}
            p.write_text(json.dumps(d))
            self.assertEqual(run(A,p).returncode,0)
            self.assertEqual(run(A,p,"--fail-on","review").returncode,1)

    def test_bad_path_or_remote_not_fetched(self):
        for s in ["https://example.invalid/openapi.json","absent-file.json","."]:
            r=run(A,s)
            self.assertEqual(r.returncode,2)
            self.assertIn("regular file",r.stderr)

    def test_malformed_and_non_finite_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            bad=Path(td)/"bad.json"
            for data in ['{','{"paths":{},"paths":{}}','{"n":1e9999}','{"n":NaN}']:
                bad.write_text(data)
                r=run(A,bad)
                self.assertEqual(r.returncode,2)
                self.assertNotIn("Traceback",r.stderr)
                self.assertFalse(r.stdout)

    def test_byte_budget(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"large.json"
            with p.open("wb") as file:
                file.truncate(MAX_SIZE+1)
            with self.assertRaisesRegex(InputError,"8 MiB"):
                load(p)


if __name__ == "__main__":
    unittest.main()
