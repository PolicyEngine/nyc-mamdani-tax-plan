"""Check a dataset's 2024 NYC tail against tax records before scoring a plan.

Usage: uv run python analysis/benchmark_gate.py <runs dir> <out dir> <NYC cut manifest>

Reads the 2024 baseline run, compares NYC's tax units over $1 million of NY AGI
with the tax year 2024 DTF figures in admin.py, and writes ``gate.json``. Exits
3 if any check fails, so a run script can stop before the 2027 scenarios and tell
a failed gate from a crash (exit 1).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from admin import GATE, QUERY_URL, TY2024_NYC
from summarize import BENCHMARK_YEAR, benchmark, load, sha256


def gate(bench: dict) -> dict:
    top = bench["classes"]["$1M+"]
    tol = GATE["tolerance"]
    pairs = {
        "tax_units_1m_plus": (top["tax_units"], TY2024_NYC["returns_1m_plus"]),
        "ny_agi_1m_plus": (top["ny_agi"], TY2024_NYC["ny_agi_1m_plus"]),
        "taxable_income_excess_over_1m": (
            bench["nyc_ti_excess_over_1m"],
            TY2024_NYC["taxable_income_excess_over_1m_lower_bound"],
        ),
    }
    checks = {}
    for name, (model, admin) in pairs.items():
        ratio = model / admin
        checks[name] = {
            "model": model,
            "admin": admin,
            "ratio": ratio,
            "passes": abs(ratio - 1) <= tol,
        }
    checks["kish_n_1m_plus"] = {
        "model": top["kish_n"],
        "minimum": GATE["min_kish_n_1m_plus"],
        "passes": top["kish_n"] >= GATE["min_kish_n_1m_plus"],
    }
    return {
        "gate": GATE,
        "admin_source": QUERY_URL,
        "checks": checks,
        "passes": all(c["passes"] for c in checks.values()),
    }


# Exit code for a dataset that fails the gate, so callers can tell it from a crash
# (Python exits 1 on an uncaught exception).
GATE_FAILS = 3


def main(runs_dir: str, out_dir: str, manifest_path: str) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(manifest_path).read_text())
    dataset_sha = manifest["output_sha256"]
    if sha256(Path(manifest["output"])) != dataset_sha:
        raise AssertionError("the NYC cut differs from its manifest")
    run = load(Path(runs_dir), "baseline", BENCHMARK_YEAR, dataset_sha)
    result = {"nyc_cut_source": manifest["source"], "nyc_cut_sha256": dataset_sha}
    result["benchmark_2024"] = benchmark(run)
    result.update(gate(result["benchmark_2024"]))
    (out / "gate.json").write_text(json.dumps(result, indent=2))
    for name, check in result["checks"].items():
        print(name, json.dumps(check))
    print("gate passes" if result["passes"] else "gate fails")
    return 0 if result["passes"] else GATE_FAILS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3]))
