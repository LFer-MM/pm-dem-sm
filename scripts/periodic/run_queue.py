"""Run the periodic-slice DEM runs in priority order, two at a time (plan of 2026-12-30).

Each job is ``python -m pm_dem_sm dem-sim`` (post-processed when it succeeds)
on a config of ``configs/simulation/periodic/`` (written by
``make_configs.py``), in ``data/raw/yade_runs/<name>[_s<seed>]``. Order:

1. sensitivity baseline, seeds 0-2 (the V12 yardstick);
2. production: make_ic then dataset, RMIC and SIC, seeds 0..N-1, plus the
   duplicate of replicate 0 of each (``_dup``: same seed, same threads);
3. the V11b-e sensitivities;
4. the calibration grid: the shared IC, 9 grid points, probes A and B.

A job whose run directory holds ``validation.json`` and every stage of its
run type is skipped; a job with some stages done resumes after the last one
(``--from-stage``). A dataset waits for its make_ic. A failed job is
logged and its dependants are skipped. Logs: ``data/raw/periodic/logs/``,
progress in ``data/raw/periodic/queue.log``.

Threads: at most 2 x 10 (keep 4 of the 24 free; user, 2026-12-30)::

    PYTHONPATH=. nohup .venv/bin/python scripts/periodic/run_queue.py &
    PYTHONPATH=. .venv/bin/python scripts/periodic/run_queue.py --list   # plan only
    PYTHONPATH=. .venv/bin/python scripts/periodic/run_queue.py --replicates 10  # extend
"""

from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path
import subprocess
import sys
import threading

from pm_dem_sm.simulation.scenario import load_scenario

CONFIGS = Path("configs/simulation/periodic")
RUNS = Path("data/raw/yade_runs")
LOGS = Path("data/raw/periodic/logs")
QUEUE_LOG = Path("data/raw/periodic/queue.log")


def jobs(replicates: int) -> list[dict]:
    """Return the jobs in priority order: ``config``, ``seed``, ``name``, ``after``."""
    out = []

    def add(config, seed=None, after=None):
        stem = Path(config).stem
        name = stem if seed is None else f"{stem}_s{seed}"
        out.append({"config": CONFIGS / f"{stem}.json", "seed": seed, "name": name,
                    "after": after})
        return name

    for s in range(3):
        add("sens_baseline_p", s)
    for s in range(replicates):
        for ic in ("rmic", "sic"):
            ic_run = add(f"sag_a_make_ic_{ic}_p", s)
            add(f"sag_a_dataset_{ic}_p", s, ic_run)
            if s == 0:
                dup = add(f"sag_a_make_ic_{ic}_p_dup", 0)
                add(f"sag_a_dataset_{ic}_p_dup", 0, dup)
    for f in sorted(CONFIGS.glob("sens_v11*_p.json")):
        add(f.stem)
    ic = add("cal_p_ic", 0)
    for f in sorted(CONFIGS.glob("cal_mup*_p.json")):
        add(f.stem, None, ic)
    add("probe_mup0p1_muw0p5_p", None, ic)
    add("probe_mup0p3_muw0p5_mur0p08_p")
    return out


def state(job) -> tuple[str, str | None]:
    """Return ``("done" | "partial" | "new", next stage)`` of a job's run directory."""
    run = RUNS / job["name"]
    stages = load_scenario(job["config"]).stages
    try:
        done = json.loads((run / "manifest.json").read_text(encoding="utf-8"))["stages"]
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return "new", None
    if all(s in done for s in stages):
        return ("done", None) if (run / "validation.json").exists() else ("post", None)
    for s in stages:
        if s not in done:
            return ("partial", s) if s != stages[0] else ("new", None)
    return "new", None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--replicates", type=int, default=5, help="Replicates per IC type.")
    p.add_argument("--parallel", type=int, default=2)
    p.add_argument("--threads", type=int, default=10)
    p.add_argument("--list", action="store_true", help="Print the plan and states; run nothing.")
    a = p.parse_args(argv)
    if a.parallel * a.threads > 20:
        raise SystemExit("at most 20 threads in all (keep 4 free)")
    todo = jobs(a.replicates)
    if a.list:
        for j in todo:
            st, nxt = state(j)
            print(f"{j['name']:45s} {st:8s} {nxt or '':8s} after {j['after'] or '-'}")
        return
    LOGS.mkdir(parents=True, exist_ok=True)
    pending = list(todo)
    finished, failed, running = set(), set(), set()
    cond = threading.Condition()

    def log(msg):
        line = f"{datetime.datetime.now():%Y-%m-%d %H:%M} {msg}"
        print(line, flush=True)
        with QUEUE_LOG.open("a") as fh:
            fh.write(line + "\n")

    def next_ready():
        """Pop the first pending job whose make_ic has finished (skipping failed ones)."""
        for j in list(pending):
            if j["after"] in failed:
                pending.remove(j)
                failed.add(j["name"])
                finished.add(j["name"])
                log(f"{j['name']}: skipped, {j['after']} failed")
            elif j["after"] is None or j["after"] in finished:
                pending.remove(j)
                return j
        return None

    def run(job):
        name = job["name"]
        ok = False
        try:
            st, nxt = state(job)
            if st == "done":
                log(f"{name}: done before, skipped")
                ok = True
                return
            if st == "post":
                cmd = [sys.executable, "-m", "pm_dem_sm", "dem-post", str(RUNS / name)]
            else:
                cmd = [sys.executable, "-m", "pm_dem_sm", "dem-sim", "--scenario",
                       str(job["config"]), "--threads", str(a.threads)]
                if job["seed"] is not None:
                    cmd += ["--seed", str(job["seed"])]
                if st == "partial":
                    cmd += ["--from-stage", nxt, "--run-dir", str(RUNS / name)]
            log(f"{name}: started ({st}{' from ' + nxt if nxt else ''})")
            with (LOGS / f"{name}.log").open("a") as fh:
                rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT).returncode
            ok = rc == 0 and state(job)[0] == "done"
            log(f"{name}: finished" if ok else
                f"{name}: FAILED (exit {rc}), see {LOGS / (name + '.log')}")
        finally:
            with cond:
                running.discard(name)
                finished.add(name)
                if not ok:
                    failed.add(name)
                cond.notify_all()

    log(f"queue: {len(todo)} jobs, {a.parallel} x {a.threads} threads")
    with cond:
        while pending or running:
            job = next_ready() if len(running) < a.parallel else None
            if job is None:
                cond.wait()
                continue
            running.add(job["name"])
            threading.Thread(target=run, args=(job,), daemon=False).start()
    log(f"queue: finished, {len(failed)} failed: {sorted(failed)}")


if __name__ == "__main__":
    main()
