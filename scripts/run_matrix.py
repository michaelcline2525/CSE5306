#!/usr/bin/env python3
import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def run(cmd: list[str]) -> None:
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> None:
    p = argparse.ArgumentParser(description="Run a benchmark matrix and append results to one CSV.")
    p.add_argument("--mode", choices=["micro", "mono"], required=True, help="Label only (you still start the right compose).")
    p.add_argument("--target", default="127.0.0.1:50050")
    p.add_argument("--out", default="results_all.csv", help="Single CSV file to append into")
    p.add_argument("--requests", type=int, default=200)
    p.add_argument("--warmup", type=int, default=10)
    p.add_argument("--snr-db", type=float, default=30.0)
    args = p.parse_args()

    out_path = Path(args.out).resolve()
    first_run = not out_path.exists()

    # Edit this matrix as you like
    experiments = [
        # Baseline scaling
        {"concurrency": 1,  "num_bits": 10_000,   "frame_size": 1000, "fec": "none",      "fault": "none"},
        {"concurrency": 5,  "num_bits": 10_000,   "frame_size": 1000, "fec": "none",      "fault": "none"},
        {"concurrency": 10, "num_bits": 10_000,   "frame_size": 1000, "fec": "none",      "fault": "none"},
        {"concurrency": 25, "num_bits": 10_000,   "frame_size": 1000, "fec": "none",      "fault": "none"},

        {"concurrency": 1,  "num_bits": 100_000,  "frame_size": 1000, "fec": "none",      "fault": "none"},
        {"concurrency": 5,  "num_bits": 100_000,  "frame_size": 1000, "fec": "none",      "fault": "none"},
        {"concurrency": 10, "num_bits": 100_000,  "frame_size": 1000, "fec": "none",      "fault": "none"},
        {"concurrency": 25, "num_bits": 100_000,  "frame_size": 1000, "fec": "none",      "fault": "none"},

        # Fault + FEC comparison (keep concurrency moderate)
        {"concurrency": 10, "num_bits": 100_000,  "frame_size": 1000, "fec": "none",      "fault": "random_flip", "flip_prob": 0.001},
        {"concurrency": 10, "num_bits": 100_000,  "frame_size": 1000, "fec": "hamming74", "fault": "random_flip", "flip_prob": 0.001},
    ]

    # Write to a temp file per run, then append to master CSV
    tmp_dir = Path("scripts/.tmp_bench")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for idx, exp in enumerate(experiments, start=1):
        label = (
            f"{args.mode}"
            f"_c{exp['concurrency']}"
            f"_bits{exp['num_bits']}"
            f"_fec{exp['fec']}"
            f"_fault{exp['fault']}"
        )

        tmp_csv = tmp_dir / f"bench_{stamp}_{idx:02d}.csv"

        cmd = [
            sys.executable, "-m", "scripts.bench",
            "--target", args.target,
            "--label", label,
            "--out", str(tmp_csv),
            "--requests", str(args.requests),
            "--warmup", str(args.warmup),
            "--concurrency", str(exp["concurrency"]),
            "--num-bits", str(exp["num_bits"]),
            "--frame-size", str(exp["frame_size"]),
            "--snr-db", str(args.snr_db),
            "--fec", exp["fec"],
            "--fault", exp["fault"],
        ]

        # Optional knobs
        if exp.get("flip_prob") is not None:
            cmd += ["--flip-prob", str(exp["flip_prob"])]

        # Run bench
        print(f"\n=== [{idx}/{len(experiments)}] {label} ===", flush=True)
        run(cmd)

        # Append tmp_csv into out_path
        if first_run:
            # First run: just move the file as the master
            tmp_csv.replace(out_path)
            first_run = False
        else:
            # Append rows without duplicating header
            with tmp_csv.open("r", encoding="utf-8") as f_in, out_path.open("a", encoding="utf-8", newline="") as f_out:
                lines = f_in.readlines()
                if not lines:
                    continue
                # Skip header line
                f_out.writelines(lines[1:])

        print(f"Appended -> {out_path}", flush=True)

    print(f"\nDone. Combined CSV: {out_path}")


if __name__ == "__main__":
    main()