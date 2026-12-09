"""TEST ONLY: train and judge one surrogate on the periodic run and one on the end-wall baseline.

Same protocol for both, production code imported read-only, outputs only
under ``data/interim/periodic_slice/surrogate/`` and ``models/periodic_slice/``::

    PYTHONPATH=. .venv/bin/python scripts/experiments/periodic_slice/surrogate_test.py \
        /home/pher/MCD/pm-dem-sm

Protocol (topic 10, "Test options"; topic 19 settings unchanged):

- A **test copy** of each run in the dataset-run layout: its record frames
  (symlinks), times from the start of the mill's rotation (the angle formula
  of ``MillBoundary`` assumes theta = omega t from t = 0; the calibrate run
  started turning at 13.4 s), the scenario, and the record wall time.
- The production 0.15 s step (D7) and 20-frame window: the first 3 s of
  each record train the model (Table 1 network, early stopping, train seed
  0), its last 15 frames seed the prediction to the end of the record
  (~16 s), SR seed 0, autoregressive.
- Training data, band and evaluation use the package's own writers
  (``_write_training``, ``_write_band``, ``evaluate_prediction``). The band
  is the single run itself (no replicate spread): the verdict is a
  diagnostic, not the study's.
- Periodic run only: the training trajectories carry z **unwrapped** (nearest
  periodic image between frames), so crossing the boundary is not a 0.6 m
  jump; the SR noise is fitted and looked up with z wrapped; predictions
  get no end-wall correction (the radial liner correction is unchanged); the
  predicted frames are wrapped back into the cell before evaluation, against
  the wrapped copy. The mill-angle formula is checked on the DEM frames
  (radial corrections of DEM positions; the run has no preview record).
"""

import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from pm_dem_sm.config import ExperimentConfig
from pm_dem_sm.data_processing import bands, integrity, period
from pm_dem_sm.data_processing import run_data_processing as rdp
from pm_dem_sm.data_processing.scaling import MillScale
from pm_dem_sm.metrics.criteria import evaluate_prediction
from pm_dem_sm.model import prediction as pr
from pm_dem_sm.model.boundary import MillBoundary
from pm_dem_sm.model.sr.loading import load_sr
from pm_dem_sm.model.training import train_and_save

T_PERIOD_S = 4.369  # K12, production (docs/data_provenance.md)
SNAPSHOT_T = [22.0, 28.0, 34.0]  # s from rotation start, inside both predictions
KEEP_EVERY = 40  # predicted frames kept after evaluation (plus the last)


class PeriodicBoundary(MillBoundary):
    """The production liner correction; no end walls (z is periodic)."""

    def correct(self, xyz, radii, t_s):
        """Radial correction only; z is left as predicted."""
        out, n_radial, _ = super().correct(
            np.column_stack([xyz[:, :2], np.full(len(xyz), self.depth_m / 2)]), radii, t_s
        )
        out[:, 2] = np.asarray(xyz, float)[:, 2]
        return out, n_radial, 0

    def check_record(self, run_dir, tol_deg=0.1):
        """Return the DEM-frame angle check (the run has no preview record)."""
        return getattr(self, "_dem_check", {"skipped": "periodic test: no preview record"})


class CellShiftedRNN:
    """The trained GRU, fed each particle's history shifted by whole cells (periodic z).

    Before each step every particle's input window is moved along z by a
    whole number of cell lengths so that its latest position lies in
    0 <= z < depth; the prediction is moved back by the same amount. The
    network then only sees z it was trained on; the trajectory stays
    continuous (unwrapped).
    """

    def __init__(self, inner, scale):
        """Wrap ``inner`` (an RNNModel) for the mill ``scale``."""
        self.inner, self.R, self.d = inner, scale.radius_m, scale.depth_m

    def predict(self, windows, batch_size=32):
        """Predict with z shifted into the cell, then shift back."""
        w = np.array(windows, np.float32, copy=True)
        z_last = w[:, -1, 2] * self.R + self.d / 2.0  # metres
        shift = (np.floor(z_last / self.d) * self.d / self.R).astype(np.float32)
        w[:, :, 2] -= shift[:, None]
        y = self.inner.predict(w, batch_size=batch_size)
        y[:, 2] += shift
        return y


class WrappedSR:
    """SR noise looked up with z wrapped into the cell (the fitted grid has one z cell)."""

    def __init__(self, inner, depth):
        """Wrap ``inner`` (an SRModel) for a cell of ``depth`` in z."""
        self.inner, self.depth = inner, depth

    def sample(self, positions, rng):
        """Draw the SR velocity with z wrapped into the cell."""
        p = np.array(positions, float, copy=True)
        p[:, 2] %= self.depth
        return self.inner.sample(p, rng)


def main(root):
    """Run both cases and write ``results.json``."""
    root = Path(root)
    out = root / "data/interim/periodic_slice/surrogate"
    models = root / "models/periodic_slice"
    results = {}
    only = os.environ.get("ONLY_CASE")
    old = out / "results.json"
    if only and old.exists():
        results.update(json.loads(old.read_text()))
    for name, src, kind in (
        ("periodic", root / "data/interim/periodic_slice/test1", "periodic"),
        ("endwalls", root / "data/raw/yade_runs/sens_baseline", "wall"),
    ):
        if only and name != only:
            continue
        print(f"\n===== {name} =====", flush=True)
        wrapped, train_run = make_copies(out / name, src, kind)
        key = name
        if kind == "periodic" and os.environ.get("TRAIN_SHIFT"):
            key += "_zcell"
        elif kind == "periodic" and os.environ.get("Z_SHIFT"):
            key += "_zshift"
        key += os.environ.get("TAG", "")
        results[key] = run_case(name, out / name, models / name, wrapped, train_run, kind)
    (out / "results.json").write_text(json.dumps(results, indent=2, default=str))
    print(json.dumps(results, indent=1, default=str))


def make_copies(base, src, kind):
    """Test copies of a run: ``run_wrapped`` (and ``run_unwrapped`` for the periodic run)."""
    man = json.loads((src / "manifest.json").read_text())
    if kind == "wall":
        t_rot0 = man["stages"]["spinup"]["sim_time_start_s"]
        idx = pd.read_csv(src / "frames_index.csv").sort_values("frame")
        times = idx["time"].to_numpy(float) - t_rot0
        rec_wall = man["stages"]["record"]["wall_s"]
    else:
        t_rot0 = 0.0
        rec = man["stages"]["record"]
        n = rec["frames"]
        times = rec["sim_time_start_s"] + man["frame_interval_s"] * (np.arange(n) + 1)
        rec_wall = rec["wall_s"]
    frames = sorted((src / "frames").glob("frame_*.parquet"))
    assert len(frames) == len(times), (len(frames), len(times))

    wrapped = base / "run_wrapped"
    (wrapped / "frames").mkdir(parents=True, exist_ok=True)
    for k, f in enumerate(frames):
        link = wrapped / "frames" / f"frame_{k:05d}.parquet"
        if not link.exists():
            link.symlink_to(f)
    pd.DataFrame({"frame": np.arange(len(times)), "time": times}).to_csv(
        wrapped / "frames_index.csv", index=False
    )
    copy_man = {
        "kind": "test_copy",
        "test_copy_of": str(src),
        "time_origin": f"start of the mill's rotation ({t_rot0} s of the source run)",
        "scenario": man["scenario"],
        "dt_s": man["dt_s"],
        "threads": man.get("threads"),
        "stages": {"record": {"wall_s": rec_wall}},
    }
    (wrapped / "manifest.json").write_text(json.dumps(copy_man, indent=2))
    if kind == "wall":
        prev = pd.read_csv(src / "preview_index.csv")
        prev = prev[prev["stage"].isin(["spinup", "record"])].copy()
        prev["time"] -= t_rot0
        prev[prev["time"] >= 0].to_csv(wrapped / "preview_index.csv", index=False)
        return wrapped, wrapped

    d = man["cell_m"][2]
    unwrapped = base / "run_unwrapped"
    (unwrapped / "frames").mkdir(parents=True, exist_ok=True)
    prev_z, ambiguous = None, 0
    for k, f in enumerate(frames):
        df = pd.read_parquet(f).sort_values("id").reset_index(drop=True)
        z = df["z"].to_numpy(np.float64)
        if prev_z is not None:
            dz = z - (prev_z % d)
            shift = np.round(dz / d) * d
            ambiguous += int((np.abs(dz - shift) > 0.5 * d - 1e-9).sum())
            z = prev_z + dz - shift
        df["z"] = z
        df.to_parquet(unwrapped / "frames" / f"frame_{k:05d}.parquet", index=False)
        prev_z = z
    for name in ("frames_index.csv", "manifest.json"):
        (unwrapped / name).write_text((wrapped / name).read_text())
    print(f"unwrapped z: range {prev_z.min():.2f} .. {prev_z.max():.2f} m, ambiguous {ambiguous}")
    (base / "unwrap.json").write_text(json.dumps({"ambiguous": ambiguous,
                                                  "z_range_last": [prev_z.min(), prev_z.max()]}))
    return wrapped, unwrapped


def run_case(name, base, model_dir, wrapped, train_run, kind):
    """Process, train, predict and evaluate one case; return its summary."""
    zcell = kind == "periodic" and bool(os.environ.get("TRAIN_SHIFT"))
    tag = os.environ.get("TAG", "")  # test-only suffix for a repeat (e.g. "_p40")
    if zcell:
        model_dir = model_dir.parent / (model_dir.name + "_zcell")
    model_dir = model_dir.parent / (model_dir.name + tag)
    cfg = ExperimentConfig()
    cfg.processing.processed_dir = base / ("processed_zcell" if zcell else "processed")
    cfg.processing.name_prefix = name
    cfg.processing.overwrite = True
    cfg.processing.rmic_snapshot_times_s = SNAPSHOT_T
    times = integrity.frame_times(wrapped)
    step = period.rnn_time_step(T_PERIOD_S, float(np.median(np.diff(times))), 0.04)
    plan = bands.frame_plan(times, float(times[0]), step["stride"], 20, cfg.frames_in)
    scale = MillScale.from_run(wrapped)
    summary = {"period": {"mean_s": T_PERIOD_S, "note": "production value (K12), not re-measured"}}
    ranking = pd.DataFrame([{"run": str(train_run), "rank": 1}])
    train_dir = rdp._write_training(
        "rmic", train_run, plan, scale, cfg, step,
        {str(train_run): {"note": "test copy, not gated"}}, ranking, None, summary,
    )
    depth = scale.depth_m
    if zcell:  # every training sample shifted by whole cells: last input z in the cell
        shift_samples(train_dir / "samples.npz", scale)
    if kind == "periodic":  # SR fit on wrapped z (one z cell)
        with np.load(train_dir / "window.npz") as w:
            data = {k: w[k] for k in w.files}
        data["pos"][..., 2] %= depth
        np.savez_compressed(train_dir / "window.npz", **data)
    if kind == "periodic":
        pairs = bands.snapshot_pairs(SNAPSHOT_T, times, plan["predicted"], step["stride"])
        wrapped = pair_consistent_run(wrapped, train_run, pairs, depth)
    band_dir = rdp._write_band(
        "rmic", [wrapped], [], plan, scale, cfg, step,
        {str(wrapped): {"passed": True, "window_signals": None}}, {"note": "test band: one run"},
    )

    cfg.training.dataset_dir = train_dir
    if os.environ.get("PATIENCE"):  # test-only override of M1's patience 20
        cfg.training.patience = int(os.environ["PATIENCE"])
    model_dir.mkdir(parents=True, exist_ok=True)
    cfg.model_path = model_dir / "rnnsr_rmic_s0.keras"
    if os.environ.get("REUSE_MODEL") and cfg.model_path.with_suffix(".meta.json").exists():
        print("reusing the trained model", cfg.model_path)
    else:
        train_and_save(cfg)

    cfg.prediction.target_run = train_run
    zcell = kind == "periodic" and bool(os.environ.get("TRAIN_SHIFT"))
    zshift = kind == "periodic" and (bool(os.environ.get("Z_SHIFT")) or zcell)
    cfg.prediction.pred_out_dir = base / (
        ("pred_sr0_zcell" if zcell else "pred_sr0_zshift" if zshift else "pred_sr0") + tag
    )
    cfg.stochastic.sr_seed = 0
    sr = load_sr(cfg.model_path)
    original = pr.MillBoundary
    if kind == "periodic":
        check = dem_angle_check(wrapped, times)

        class _B(PeriodicBoundary):
            _dem_check = check

        pr.MillBoundary = _B
        sr = WrappedSR(sr, depth)
    model = None
    if zshift:
        from pm_dem_sm.model.rnn.loading import load_rnn

        model = CellShiftedRNN(load_rnn(cfg.model_path), scale)
    try:
        pm = pr.predict_frames(cfg, model=model, sr_model=sr)
    finally:
        pr.MillBoundary = original

    pred = cfg.prediction.pred_out_dir
    if kind == "periodic":
        pairs = json.loads((band_dir / "manifest.json").read_text())["snapshots"]["pairs"]
        pair_consistent_pred(pred / "pred_frames", pairs, depth)
        pm["target_run"] = str(wrapped)
        pm["test_note"] = (
            "z wrapped into the cell after prediction, except each snapshot pair's later frame, "
            "kept in the earlier frame's periodic image; target = pair-consistent copy"
            + ("; GRU inputs shifted by whole cells (latest z in the cell)" if zshift else "")
        )
        (pred / "manifest.json").write_text(json.dumps(pm, indent=2, default=str))
    ev = evaluate_prediction(pred, band_dir)
    files = sorted((pred / "pred_frames").glob("pred_frame_*.parquet"))
    for i, f in enumerate(files[:-1]):
        if i % KEEP_EVERY:
            f.unlink()
    meta = json.loads((model_dir / "rnnsr_rmic_s0.meta.json").read_text())
    return {
        "verdict": ev["verdict"],
        "lacey": {k: v for k, v in ev["lacey"].items() if not isinstance(v, list)},
        "snapshots": ev["snapshots"],
        "charge_shape": ev["charge_shape"],
        "corrections": ev["corrections"],
        "training": {
            k: meta["training"][k] for k in ("epochs_run", "best_epoch", "best_val_loss", "patience")
        },
        "train_seconds": meta["train_seconds"],
        "predict_seconds": pm["predict_seconds"],
        "angle_check": pm["angle_check"],
        "window_s": [float(times[plan["window"][0]]), float(times[plan["window"][-1]])],
        "predicted": [float(times[plan["predicted"][0]]), float(times[plan["predicted"][-1]]),
                      len(plan["predicted"])],
    }


def shift_samples(path, scale):
    """Shift each training sample (inputs and target) by whole cells: last input z in the cell.

    The same rule as :class:`CellShiftedRNN` at prediction time, so the
    network is trained and run on the same z range.
    """
    with np.load(path) as f:
        data = {k: f[k] for k in f.files}
    R, d = scale.radius_m, scale.depth_m
    z_last = data["X"][:, -1, 2].astype(np.float64) * R + d / 2.0
    shift = (np.floor(z_last / d) * d / R).astype(np.float32)
    data["X"][:, :, 2] -= shift[:, None]
    data["y"][:, 2] -= shift
    np.savez_compressed(path, **data)
    print(f"shifted {int((shift != 0).sum())} of {len(shift)} samples by whole cells")


def pair_consistent_run(wrapped, unwrapped, pairs, depth):
    """Copy of the wrapped run whose snapshot frames k1 sit in frame k0's periodic image.

    Speed and granular temperature are position changes over one RNNSR step;
    with z wrapped, a particle crossing the boundary in that step would get a
    0.6 m jump. Only the k1 frames of the snapshot pairs differ from the
    wrapped copy (their z may lie up to one step's travel outside the cell).
    """
    out = wrapped.parent / "run_pairs"
    (out / "frames").mkdir(parents=True, exist_ok=True)
    k1s = {k1: k0 for k0, k1 in pairs}
    for f in sorted((wrapped / "frames").glob("frame_*.parquet")):
        k = int(f.stem.split("_")[-1])
        dst = out / "frames" / f.name
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        if k in k1s:
            a = pd.read_parquet(unwrapped / "frames" / f"frame_{k1s[k]:05d}.parquet").sort_values("id")
            b = pd.read_parquet(unwrapped / "frames" / f.name).sort_values("id")
            shift = a["z"].to_numpy() - a["z"].to_numpy() % depth
            b["z"] = b["z"].to_numpy() - shift
            b.to_parquet(dst, index=False)
        else:
            dst.symlink_to(f.resolve())
    for name in ("frames_index.csv", "manifest.json"):
        (out / name).write_text((wrapped / name).read_text())
    return out


def pair_consistent_pred(frames_dir, pairs, depth):
    """Wrap predicted z into the cell; snapshot frames k1 in frame k0's image (as the band)."""
    path = lambda k: frames_dir / f"pred_frame_{k:05d}.parquet"  # noqa: E731
    k1s = {k1: k0 for k0, k1 in pairs}
    fixed = {}
    for k1, k0 in k1s.items():
        a = pd.read_parquet(path(k0)).sort_values("id")
        b = pd.read_parquet(path(k1)).sort_values("id")
        shift = a["z"].to_numpy() - a["z"].to_numpy() % depth
        b["z"] = b["z"].to_numpy() - shift
        fixed[k1] = b
    for f in frames_dir.glob("pred_frame_*.parquet"):
        k = int(f.stem.split("_")[-1])
        if k in fixed:
            fixed[k].to_parquet(f, index=False)
        else:
            df = pd.read_parquet(f)
            df["z"] = df["z"] % depth
            df.to_parquet(f, index=False)


def dem_angle_check(run, times):
    """Radial corrections the formula's liner would make to DEM frames (expect ~0)."""
    b = MillBoundary.from_scenario(integrity.load_scenario(run))
    n, total = 0, 0
    for k in range(0, len(times), 25):
        df = pd.read_parquet(run / "frames" / f"frame_{k:05d}.parquet")
        _, nr, _ = b.correct(df[["x", "y", "z"]].to_numpy(float), df["r"].to_numpy(float),
                             float(times[k]))
        n += 1
        total += nr
    return {"dem_frames_checked": n, "dem_radial_corrections": total,
            "note": "periodic test: angle formula checked on DEM positions instead of a record"}


if __name__ == "__main__":
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    main(sys.argv[1])
