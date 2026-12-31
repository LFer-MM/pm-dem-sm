"""Write the periodic-slice scenario configs (configs/simulation/periodic/).

Each config is an existing end-wall config with ``mill.end_walls`` set to
``"periodic"``, a ``_p`` name and, where it loads an initial condition, the
periodic IC (docs/scientific_rationale/10_mill_geometry.md, "Periodic slice";
plan decided 2026-12-30):

- production: make_ic and dataset, RMIC and SIC (replicates by ``--seed``);
- duplicates of replicate 0 (``_dup``: same seed and threads, own IC);
- sensitivity baseline (3 seeds) and the V11b-e sensitivities;
- calibration: the 3 x 3 grid and probe A on one shared periodic IC
  (``cal_p_ic``, the grid's materials at mu_r 0.13), probe B (mu_r 0.08,
  another material set) with its own fill.

Run from the repository root::

    PYTHONPATH=. .venv/bin/python scripts/periodic/make_configs.py
"""

from __future__ import annotations

import json
from pathlib import Path

SRC = Path("configs/simulation")
OUT = SRC / "periodic"
RUNS = "data/raw/yade_runs"


def main():
    OUT.mkdir(exist_ok=True)
    written = []

    def put(src, name, run=None):
        cfg = json.loads((SRC / src).read_text(encoding="utf-8"))
        cfg["name"] = name
        cfg["mill"]["end_walls"] = "periodic"
        if run is not None:
            cfg["run"] = run
        path = OUT / f"{name}.json"
        path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        written.append(path)

    for ic in ("rmic", "sic"):
        for dup in ("", "_dup"):
            put(f"sag_a_make_ic_{ic}.json", f"sag_a_make_ic_{ic}_p{dup}")
            put(f"sag_a_dataset_{ic}.json", f"sag_a_dataset_{ic}_p{dup}",
                {"type": "dataset", "ic_dir": f"{RUNS}/sag_a_make_ic_{ic}_p{dup}_s{{seed}}"})

    sens = SRC / "sensitivity"
    put("sensitivity/sens_baseline.json", "sens_baseline_p")
    for f in sorted(sens.glob("sens_v11[b-e]_*.json")):
        put(f"sensitivity/{f.name}", f"{f.stem}_p")

    cal = SRC / "calibration"
    shared = {"type": "calibrate", "ic_dir": f"{RUNS}/cal_p_ic_s0"}
    put("calibration/cal_mup0p3_muw0p5.json", "cal_p_ic", {"type": "make_ic"})
    for f in sorted(cal.glob("cal_mup*_muw*.json")):
        put(f"calibration/{f.name}", f"{f.stem}_p", shared)
    put("calibration/probes/probe_mup0p1_muw0p5.json", "probe_mup0p1_muw0p5_p", shared)
    put("calibration/probes/probe_mup0p3_muw0p5_mur0p08.json", "probe_mup0p3_muw0p5_mur0p08_p",
        {"type": "calibrate"})
    for p in written:
        print(p)


if __name__ == "__main__":
    main()
