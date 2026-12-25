"""CLI: python -m contractlens BEFORE.json AFTER.json"""
import argparse
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys
import unicodedata

from .html_report import render_html
from . import __version__, compare, InputError

MAX_SIZE = 8 * 1024 * 1024


def load(path):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise InputError(f"duplicate object key {key!r}")
            out[key] = value
        return out

    def numeric(s):
        if len(s) > 512:
            raise InputError("numeric literal exceeds precision budget")
        val = float(s)
        if not math.isfinite(val):
            raise InputError("nonfinite numeric literal")
        # Do not silently round two different JSON decimals into the same float.
        try:
            exact = Decimal(s)
            if exact == exact.to_integral_value():
                # Integral exponent/decimal syntax is still the exact JSON integer value.
                return int(exact)
            if exact != Decimal(str(val)):
                raise InputError("decimal numeric literal cannot be compared without precision loss")
        except InvalidOperation:
            raise InputError("invalid decimal numeric literal") from None
        return val
    try:
        p = Path(path)
        if not p.is_file():
            raise InputError("expected a local regular file")
        with p.open("rb") as f:
            data = f.read(MAX_SIZE + 1)
        if len(data) > MAX_SIZE:
            raise InputError("file exceeds the 8 MiB limit")
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=pairs, parse_float=numeric,
                          parse_constant=lambda x: numeric(x))
    except (OSError, ValueError, RecursionError) as e:
        raise InputError(f"{path}: {e}") from None


def clean(s):
    return "".join(c if unicodedata.category(c)[0] != "C" else ascii(c)[1:-1] for c in str(s))


def render(report):
    tally = " · ".join(f"{n} {name}" for name, n in report["summary"].items())
    lines = ["ContractLens  |  " + tally]
    if not report["findings"]:
        lines.append("No differences under the supported rules (not a compatibility proof).")
    for f in report["findings"]:
        lines += ["", f"[{f['level'].upper()}] {clean(f['operation'])}  ({f['rule']})",
                  f"  {clean(f['message'])}", "  " + (clean(f['location']) or "/")]
    return "\n".join(lines)


def _configure_output():
    """Use UTF-8 for pipes and files, without changing an interactive console."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        isatty = getattr(stream, "isatty", None)
        if callable(reconfigure) and callable(isatty) and not isatty():
            reconfigure(encoding="utf-8", errors="backslashreplace")


def main(argv=None):
    _configure_output()
    p = argparse.ArgumentParser(description="Review two local OpenAPI 3.0/3.1 JSON contracts from an old client's perspective.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--format", choices=("text", "json", "html"), default="text")
    p.add_argument("--fail-on", choices=("breaking", "review", "never"), default="breaking",
                   help="review also fails on breaking findings (default: breaking)")
    args = p.parse_args(argv)
    try:
        report = compare(load(args.before), load(args.after))
    except (ValueError, RecursionError) as e:
        print(f"contractlens: {clean(e)}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True) if args.format == "json" else render_html(report) if args.format == "html" else render(report))
    counts = report["summary"]
    return int(args.fail_on != "never" and (counts["breaking"] > 0 or (args.fail_on == "review" and counts["review"] > 0)))


if __name__ == "__main__":
    sys.exit(main())
