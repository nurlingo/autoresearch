# Baselines on granular-100x100-v1.0 (evaluator v2.3)

Produced by `python3 -I study3/tools/run_baselines21.py <frozen-corpus-dir>` on 2026-11-29.
Fixed baselines only; scoring them on the test split selects nothing. The deployed
production component (0.7844 test micro F1) and the agent runs are in [RUNS.md](RUNS.md).

| system | split | micro F1 | exact F1 | macro F1 | loc F1 | cost 2:1 | cost 1:1 | predicted | located | TP |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| predict nothing | train | 0.000 | 0.000 | 0.000 | 0.000 | 45.6 | 22.8 | 0 | 0 | 0 |
| plain diff | train | 0.545 | 0.530 | 0.186 | 0.787 | 17.7 | 15.2 | 231 | 205 | 142 |
| oracle | train | 1.000 | 1.000 | 1.000 | 1.000 | 0.0 | 0.0 | 290 | 290 | 290 |
| predict nothing | test | 0.000 | 0.000 | 0.000 | 0.000 | 55.7 | 27.9 | 0 | 0 | 0 |
| plain diff | test | 0.491 | 0.484 | 0.179 | 0.755 | 27.9 | 22.9 | 139 | 120 | 78 |
| oracle | test | 1.000 | 1.000 | 1.000 | 1.000 | 0.0 | 0.0 | 179 | 179 | 179 |

Plain diff per-label test F1: substitution_mistake 0.79 (67 gold / 70 pred), omission_mistake
0.96 (25/23), insertion_mistake 0.04 (3/46, mostly opening formulas); zero on all seven
corrected and benign labels (84 of 179 test events).

MIN_SPAN sweep, plain diff micro F1 (0.05 / 0.25 / 0.50 / 0.75 / 1.00):
train 0.568 / 0.557 / 0.545 / 0.530 / 0.530; test 0.516 / 0.503 / 0.491 / 0.491 / 0.484.

## Earlier production detectors (scored 2026-11-29)

| system | split | micro F1 | exact F1 | macro F1 | loc F1 | cost 2:1 |
|---|---|---:|---:|---:|---:|---:|
| hand-built production components (`baselines/incumbent19.py`, FMR at `cd7b343^`) | train | 0.536 | 0.488 | 0.195 | 0.745 | 18.1 |
| same | test | 0.483 | 0.422 | 0.221 | 0.722 | 31.7 |
| pilot agent detector, deployed 2026-09-10 (FMR `cd7b343`), isolated container | train | 0.707 | 0.685 | 0.611 | 0.841 | 11.9 |
| same | test | 0.784 | 0.743 | 0.577 | 0.832 | 16.1 |

The pilot detector is the "deployed" row in RUNS.md (0.7844 reproduced exactly). Since
2026-09-17 production runs run 3's solution (`event_detection.py` sha256 076ea4c8…, identical
locally and on the server as of 2026-11-29). Neither earlier detector saw these annotations.
