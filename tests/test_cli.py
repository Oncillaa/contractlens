import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from contractlens.__main__ import load, main, MAX_SIZE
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

    def test_utf8_redirected_even_with_cp1252(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        cmd = [sys.executable, "-m", "contractlens", A, B]
        result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.decode("utf-8").splitlines(), (ROOT/"examples/report.txt").read_text(encoding="utf-8").splitlines())
        self.assertIn("→".encode("utf-8"), result.stdout)
        error = subprocess.run([*cmd, "--unknown-猫"], cwd=ROOT, env=env, capture_output=True)
        self.assertEqual(error.returncode, 2)
        self.assertIn("猫", error.stderr.decode("utf-8"))

    def test_stringio_streams_supported(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main([A, B]), 1)
        self.assertIn("→", out.getvalue())
        self.assertEqual(err.getvalue(), "")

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
            d=json.loads(Path(A).read_text(encoding="utf-8"))
            d["paths"]["/items"]["get"]["responses"]["429"]={"description":"Rate limit"}
            p.write_text(json.dumps(d), encoding="utf-8")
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
                bad.write_text(data, encoding="utf-8")
                r=run(A,bad)
                self.assertEqual(r.returncode,2)
                self.assertNotIn("Traceback",r.stderr)
                self.assertFalse(r.stdout)

    def test_decimal_precision_loss_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td)/"good.json"
            bad = Path(td)/"bad.json"
            good.write_text('{"openapi":"3.1.0","paths":{},"x-number":0.1}', encoding="utf-8")
            bad.write_text('{"openapi":"3.1.0","paths":{},"x-number":0.10000000000000001}', encoding="utf-8")
            self.assertEqual(run(good, good).returncode, 0)
            result = run(good, bad)
            self.assertEqual(result.returncode, 2)
            self.assertIn("precision loss", result.stderr)
            self.assertFalse(result.stdout)

    def test_exact_integral_exponent_and_decimal_forms(self):
        with tempfile.TemporaryDirectory() as td:
            a = Path(td)/"before.json"
            b = Path(td)/"after.json"
            template = '{"openapi":"3.1.0","paths":{"/x":{"post":{"requestBody":{"content":{"application/json":{"schema":{"maximum":NUMBER}}}},"responses":{"200":{"description":"ok"}}}}}}'
            a.write_text(template.replace('NUMBER','1e23'), encoding="utf-8")
            b.write_text(template.replace('NUMBER','99999999999999991611392'), encoding="utf-8")
            self.assertEqual(run(a,b).returncode,1)
            b.write_text(template.replace('NUMBER','100000000000000000000000'), encoding="utf-8")
            self.assertEqual(run(a,b).returncode,0)
            a.write_text(template.replace('NUMBER','9007199254740993.0'), encoding="utf-8")
            b.write_text(template.replace('NUMBER','9007199254740992.0'), encoding="utf-8")
            self.assertEqual(run(a,b).returncode,1)

    def test_byte_budget(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"large.json"
            with p.open("wb") as file:
                file.truncate(MAX_SIZE+1)
            with self.assertRaisesRegex(InputError,"8 MiB"):
                load(p)


if __name__ == "__main__":
    unittest.main()
