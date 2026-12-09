"""The four cases of the surrogate study (C18-4; topics 17-19).

Kishida's four cases (docs/scientific_rationale/17_data_processing.md, D1):
a model trained on the randomly mixed condition (RMIC) and one trained on
the segregated condition (SIC), each predicting the chosen run of both
conditions, every prediction with SR seeds 0-4 (seed 0 gives the verdict;
docs/scientific_rationale/18_acceptance_criteria.md, E6).

:func:`case_configs` writes every setting out (no reliance on defaults) with
paths relative to the data root, :func:`write_case_configs` stores them as
JSON (``configs/surrogate/``) so each run has a complete record, and
:func:`run_cases` trains the two models, predicts, evaluates against the
band of the target's condition and writes one summary table.
"""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

from ..config import (
    REPO_ROOT,
    ExperimentConfig,
    PredictionOptions,
    StochasticOptions,
    TrainingOptions,
)
from ..provenance import write_json

# --- Constants ---------------------------------------------------------------

#: Case -> (model's condition, target's condition) (Kishida 2025, Table 2).
CASES = {1: ("rmic", "rmic"), 2: ("rmic", "sic"), 3: ("sic", "rmic"), 4: ("sic", "sic")}
#: SR seeds of every prediction; seed 0 gives the verdict.
SR_SEEDS = (0, 1, 2, 3, 4)
#: Cases that carry the verdict on the surrogate (E1); 3-4 test Kishida's requirement.
JUDGED_CASES = (1, 2)


# --- Public functions --------------------------------------------------------


def case_configs(
    root=REPO_ROOT,
    processed_dir="data/processed",
    prefix="sag_a",
    models_dir="models",
    predictions_dir="data/interim/predictions",
) -> dict:
    """All training and prediction configurations, every setting written out.

    The training datasets are the processed ``<prefix>_train_<condition>_s<k>``
    folders under ``root``; each target is the run its condition's dataset
    was made from. Paths are stored relative to ``root``.

    Args:
        root: Data root (the repository holding ``data/``).
        processed_dir: Processed-data folder, relative to ``root``.
        prefix: Processed folder prefix.
        models_dir: Where the two models are written, relative to ``root``.
        predictions_dir: Where each prediction gets its folder, relative to ``root``.

    Returns:
        dict: ``train_<condition>`` and ``case<n>_sr<seed>`` -> ExperimentConfig.

    Raises:
        FileNotFoundError: If a condition has no single training dataset.
    """
    root = Path(root)
    datasets = {}
    for condition in ("rmic", "sic"):
        found = sorted((root / processed_dir).glob(f"{prefix}_train_{condition}_s*"))
        if len(found) != 1:
            raise FileNotFoundError(
                f"expected one {prefix}_train_{condition}_s* in {root / processed_dir}"
            )
        manifest = json.loads((found[0] / "manifest.json").read_text(encoding="utf-8"))
        datasets[condition] = {
            "dir": Path(processed_dir) / found[0].name,
            "run": _relative(manifest["source_run"], root),
            "name": found[0].name.split("_train_")[1],
        }

    base = _repo_relative(
        ExperimentConfig(
            do_simulate=False,
            do_process=False,
            do_train=False,
            do_predict=False,
            do_metrics=False,
            do_visualization=False,
            frames_in=15,
        )
    )
    out = {}
    for condition, ds in datasets.items():
        out[f"train_{condition}"] = replace(
            base,
            do_train=True,
            model_path=Path(models_dir) / f"rnnsr_{ds['name']}.keras",
            training=TrainingOptions(
                dataset_dir=ds["dir"],
                epochs=20,
                early_stopping=True,
                patience=20,
                max_updates=540_000,
                batch_size=500,
                learning_rate=0.01,
                gru_units=20,
                dense_units=15,
                train_seed=0,
            ),
            stochastic=StochasticOptions(
                enabled=True,
                velocity_cell_size=4 * 0.1397,
                velocity_cell_depth=None,
                velocity_min_particles_per_cell=15,
                sr_seed=0,
            ),
        )
    for case, (model_condition, target_condition) in CASES.items():
        train = out[f"train_{model_condition}"]
        for seed in SR_SEEDS:
            out[f"case{case}_sr{seed}"] = replace(
                train,
                do_train=False,
                do_predict=True,
                prediction=PredictionOptions(
                    target_run=datasets[target_condition]["run"],
                    autoregressive=True,
                    predict_until_end=True,
                    max_steps=200,
                    predict_batch_size=2048,
                    pred_out_dir=Path(predictions_dir) / f"case{case}_sr{seed}",
                ),
                stochastic=replace(train.stochastic, sr_seed=seed),
            )
    return out


def write_case_configs(configs: dict, out_dir) -> list[Path]:
    """Write each configuration as ``<out_dir>/<name>.json`` (the record of every run)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, config in configs.items():
        path = out / f"{name}.json"
        path.write_text(json.dumps(config.to_dict(), indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def run_cases(configs: dict, names=None, root=REPO_ROOT, summary_path=None) -> list[dict]:
    """Train (if needed), predict and evaluate the named runs; write a summary.

    Args:
        configs: From :func:`case_configs` (paths relative to ``root``).
        names: Prediction names to run (e.g. ``["case1_sr0"]`` for the pilot);
            ``None`` runs all 20.
        root: Data root the relative paths are resolved from.
        summary_path: Where to write the summary JSON (``None``: not written).

    Returns:
        list[dict]: One row per prediction: case, seed, verdict and key values.
    """
    from ..metrics.criteria import evaluate_prediction
    from ..tf_quiet import silence_tensorflow
    from .prediction import predict_frames
    from .training import train_and_save

    silence_tensorflow()
    root = Path(root)
    names = names or [n for n in configs if n.startswith("case")]
    rows = []
    for name in names:
        case = int(name[4 : name.index("_")])
        model_condition, target_condition = CASES[case]
        train = _resolve(configs[f"train_{model_condition}"], root)
        if not train.model_path.with_suffix(".meta.json").is_file():
            train_and_save(train)
        config = _resolve(configs[name], root)
        manifest = predict_frames(config)
        dataset = train.training.dataset_dir
        ds_manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
        band_dir = dataset.parent / (
            dataset.name.split("_train_")[0] + f"_band_{target_condition}"
        )
        result = evaluate_prediction(
            config.prediction.pred_out_dir, band_dir, ds_manifest.get("processing_seconds")
        )
        speed = result["computing_speed"]
        rows.append(
            {
                "name": name,
                "case": case,
                "judged": case in JUDGED_CASES,
                "sr_seed": manifest["sr_seed"],
                "passed": result["verdict"]["passed"],
                **{f"pass_{k}": v for k, v in result["verdict"].items() if k != "passed"},
                "lacey_share_inside": result["lacey"]["share_inside"],
                "lacey_mean_relative_error": result["lacey"]["mean_relative_error"],
                "corrections_radial": manifest["corrections"]["radial_total"],
                "speed_prediction_only": speed["speed_prediction_only"],
                "speed_all_steps": speed["speed_all_steps"],
            }
        )
        if summary_path:
            write_json(Path(summary_path), {"rows": rows})
    return rows


# --- Private helper functions ------------------------------------------------


def _repo_relative(config: ExperimentConfig) -> ExperimentConfig:
    """``config`` with every absolute default path under the repository stored relative to it.

    The package's default paths (``data/...``, ``models/...``) are absolute,
    from wherever the code runs (a worktree, a clone); written out as they
    are, the case records would only work on that checkout.
    """
    prefix = str(REPO_ROOT) + "/"

    def walk(value):
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, str) and value.startswith(prefix):
            return value[len(prefix) :]
        return value

    return ExperimentConfig.from_dict(walk(config.to_dict()))


def _relative(path, root: Path) -> Path:
    """``path`` relative to ``root`` (or to its ``data/`` part), else unchanged."""
    p = Path(path)
    try:
        return p.relative_to(root)
    except ValueError:
        parts = p.parts
        return Path(*parts[parts.index("data") :]) if "data" in parts else p


def _resolve(config: ExperimentConfig, root: Path) -> ExperimentConfig:
    """The config with its relative file paths resolved from ``root``."""

    def full(path):
        return path if path is None or Path(path).is_absolute() else root / path

    return replace(
        config,
        model_path=full(config.model_path),
        training=replace(config.training, dataset_dir=full(config.training.dataset_dir)),
        prediction=replace(
            config.prediction,
            target_run=full(config.prediction.target_run),
            pred_out_dir=full(config.prediction.pred_out_dir),
        ),
    )
