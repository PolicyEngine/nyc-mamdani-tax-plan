"""Differential check: this repo's reform against policyengine-us's own.

The fixed upstream reform (policyengine-us >= the #9683 fix, installed in
``.venv-upstream``) and this repo's reform (under the pinned 2.2.2) are two
implementations of one rule, so each household's change in NYC income tax must
match. The pinned contributed reform levies the tax once per tax-unit member;
the last test pins that behaviour so the README's description of it stays true.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_PYTHON = ROOT / ".venv-upstream" / "bin" / "python"
SCRIPT = ROOT / "tests" / "upstream_delta.py"
YEAR = 2026


def deltas(python: str, mode: str) -> dict:
    out = subprocess.run(
        [python, str(SCRIPT), mode, str(YEAR)],
        capture_output=True,
        text=True,
        check=True,
        cwd=ROOT,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def local():
    return deltas(sys.executable, "local")


@pytest.mark.skipif(not UPSTREAM_PYTHON.exists(), reason="no .venv-upstream")
def test_matches_fixed_upstream_reform(local):
    upstream = deltas(str(UPSTREAM_PYTHON), "contrib")
    # Same rule, different model versions: compare each against its own NYC
    # taxable income, then the two against each other.
    for result in (local, upstream):
        ti = np.asarray(result["nyc_taxable_income"])
        expected = 0.02 * np.maximum(ti - 1_000_000, 0)
        np.testing.assert_allclose(result["delta"], expected, rtol=1e-6, atol=0.01)
    np.testing.assert_allclose(local["delta"], upstream["delta"], atol=1.0)


def test_pinned_contrib_reform_levies_per_member(local):
    pinned = deltas(sys.executable, "contrib")
    ratio = np.divide(
        pinned["delta"],
        local["delta"],
        out=np.full(len(local["delta"]), np.nan),
        where=np.asarray(local["delta"]) > 0,
    )
    # Household 1 is single (1 member); household 2 is a couple with 2 kids.
    assert ratio[0] == pytest.approx(1.0)
    assert ratio[1] == pytest.approx(4.0)
