"""Write the case configurations, then train, predict and evaluate the four cases.

Usage (from the repository root, with the ml dependencies installed)::

    python scripts/surrogate/run_cases.py --write-configs      # configs/surrogate/*.json
    python scripts/surrogate/run_cases.py --pilot              # case 1, SR seed 0
    python scripts/surrogate/run_cases.py                      # all 4 cases x 5 SR seeds

``--root`` points at the repository holding ``data/`` (default: this one).
The summary goes to ``reports/surrogate/summary.json`` under the root.
Decisions: docs/scientific_rationale/17-19.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pm_dem_sm.config import REPO_ROOT
from pm_dem_sm.model.cases import case_configs, run_cases, write_case_configs


def main(argv=None) -> int:
    """Parse arguments and run."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="repository holding data/")
    parser.add_argument(
        "--write-configs", action="store_true", help="only write configs/surrogate/"
    )
    parser.add_argument("--pilot", action="store_true", help="run case 1 with SR seed 0 only")
    parser.add_argument("--only", nargs="+", metavar="NAME", help="run these, e.g. case2_sr0")
    args = parser.parse_args(argv)

    configs = case_configs(root=args.root)
    write_case_configs(configs, REPO_ROOT / "configs" / "surrogate")
    if args.write_configs:
        return 0
    names = ["case1_sr0"] if args.pilot else args.only
    summary = (
        args.root / "reports" / "surrogate" / ("pilot.json" if args.pilot else "summary.json")
    )
    summary.parent.mkdir(parents=True, exist_ok=True)
    for row in run_cases(configs, names=names, root=args.root, summary_path=summary):
        print(row)
    print(f"Summary: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
