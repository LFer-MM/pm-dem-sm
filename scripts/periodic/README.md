# Periodic-slice dataset (production option, decided 2026-12-30)

Rationale, implementation and what is re-run:
`docs/scientific_rationale/10_mill_geometry.md`, "Periodic slice: production
option". The scenario option is `mill.end_walls: "periodic"`.

```bash
# configs (configs/simulation/periodic/, from the end-wall configs)
PYTHONPATH=. .venv/bin/python scripts/periodic/make_configs.py

# plan and state of every run
PYTHONPATH=. .venv/bin/python scripts/periodic/run_queue.py --list

# run the queue (2 runs x 10 threads; resumable: rerun after an interruption)
PYTHONPATH=. nohup .venv/bin/python scripts/periodic/run_queue.py > /dev/null 2>&1 &
tail -f data/raw/periodic/queue.log

# more replicates later (same code and configs; finished runs are skipped)
PYTHONPATH=. nohup .venv/bin/python scripts/periodic/run_queue.py --replicates 10 > /dev/null 2>&1 &
```

Runs go to `data/raw/yade_runs/<name>[_s<seed>]`, logs to
`data/raw/periodic/logs/`. The smoke configs (`smoke_*_p.json`, 0.6 m deep,
360 particles) check the code path in minutes.

The surrogate pipeline refuses periodic runs until phase B (periodic z in
processing, training and prediction).
