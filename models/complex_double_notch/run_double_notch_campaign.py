# -*- coding: utf-8 -*-
"""
models/complex_double_notch/run_double_notch_campaign.py
========================================================
Launcher for Problem 2 (Double Notch Symmetrical Crack Coalescence)
Task: METHOD-C-COMPLEX-MODELS
Goal: METHOD_C_COMPLEX_MODELS_V1
Correlation: HND-METHOD-C-COMPLEX-004
"""

import sys
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from double_notch_runtime import LocalRunner


def find_latest_checkpoint(results_dir):
    checkpoints = sorted(results_dir.glob("PK_METHOD_C_DOUBLE_NOTCH_*_checkpoint.json"))
    if not checkpoints:
        return None
    best_c = -1
    best_cp = None
    for cp in checkpoints:
        try:
            data = json.loads(cp.read_text(encoding='utf-8'))
            summary = data.get("summary", {})
            if summary.get("status") != "CONVERGED_AUDITED":
                continue
            c = summary.get("cycle", -1)
            if c > best_c:
                best_c = c
                best_cp = cp
        except Exception:
            continue
    return best_cp


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run Method C Problem 2 Campaign (Double Notch Symmetrical Crack Coalescence)")
    parser.add_argument("--run-dir", default=str(HERE / "run_campaign"), help="Execution working directory")
    parser.add_argument("--publish-dir", default=str(HERE / "campaign_results"), help="Publication evidence directory")
    parser.add_argument("--cpus", type=int, default=4, help="SMP CPUs for Abaqus solver (default: 4)")
    parser.add_argument("--max-cycles", type=int, default=12, help="Maximum adaptive cycles (default: 12)")
    parser.add_argument("--donor", default=None, help="Explicit donor checkpoint to resume from")
    parser.add_argument("--donor-checkpoint", default=None, help="Alias for donor checkpoint")
    args = parser.parse_args()

    publish_dir = Path(args.publish_dir).resolve()
    donor_arg = args.donor or args.donor_checkpoint
    if donor_arg:
        latest_cp = Path(donor_arg).resolve()
    else:
        target_cp = publish_dir / "PK_METHOD_C_DOUBLE_NOTCH_CYCLE4_checkpoint.json"
        if target_cp.exists():
            latest_cp = target_cp
        else:
            latest_cp = find_latest_checkpoint(publish_dir)

    if latest_cp:
        print(f"Resuming campaign from donor checkpoint: {latest_cp.name}")
    runner = LocalRunner(
        run_dir=Path(args.run_dir).resolve(),
        publish_dir=publish_dir,
        cpus=args.cpus,
        max_cycles=args.max_cycles,
        donor_checkpoint=latest_cp
    )
    runner.execute()
