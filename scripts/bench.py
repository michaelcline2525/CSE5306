#!/usr/bin/env python3
"""
bench.py - Benchmark CloudBER orchestrator end-to-end latency + throughput.

Key improvement vs initial version:
  - Reuses a gRPC channel + stub per worker thread (reduces connection overhead).

Runs against Orchestrator gRPC at --target (default localhost:50050).

Outputs:
  - prints summary stats (throughput, p50/p95/p99)
  - writes CSV (default: bench_results.csv)
"""

import argparse
import csv
import statistics
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import grpc

from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc


# -----------------------------
# Mapping helpers (CLI -> proto)
# -----------------------------

FEC_MAP = {
    "none": pb.FEC_NONE,
    "parity": pb.FEC_PARITY,
    "hamming74": pb.FEC_HAMMING74,
}

FAULT_MODE_MAP = {
    "none": pb.FAULT_NONE,
    "random_flip": pb.RANDOM_FLIP,
    "drop_frame": pb.DROP_FRAME,
    "burst": pb.BURST,
    "corrupt_payload": pb.CORRUPT_PAYLOAD,
}


def build_fault_profile(args: argparse.Namespace) -> pb.FaultProfile:
    return pb.FaultProfile(
        mode=FAULT_MODE_MAP[args.fault],
        seed=int(args.fault_seed),
        flip_prob=float(args.flip_prob),
        drop_frame_prob=float(args.drop_prob),
        burst_prob=float(args.burst_prob),
        burst_len_bits=int(args.burst_len_bits),
        corrupt_payload_prob=float(args.corrupt_prob),
        truncate_prob=float(args.truncate_prob),
    )


def build_request(args: argparse.Namespace, job_id: str) -> pb.SimulationRequest:
    req = pb.SimulationRequest(
        job_id=job_id,
        num_bits=int(args.num_bits),
        frame_size=int(args.frame_size),
        snr_db=float(args.snr_db),
        fec_mode=FEC_MAP[args.fec],
        fault_profile=build_fault_profile(args),
    )
    # bitgen_seed is optional depending on your proto version
    if hasattr(req, "bitgen_seed"):
        req.bitgen_seed = int(args.bitgen_seed)
    return req


# -----------------------------
# Benchmark core
# -----------------------------

@dataclass
class Sample:
    ok: bool
    latency_ms: float
    status: Optional[int] = None
    ber: Optional[float] = None
    err: Optional[str] = None


def percentile(sorted_vals: List[float], pct: float) -> float:
    """pct in [0,100], linear interpolation."""
    if not sorted_vals:
        return float("nan")
    if pct <= 0:
        return sorted_vals[0]
    if pct >= 100:
        return sorted_vals[-1]
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return sorted_vals[f]
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def write_csv(path: str, rows: List[dict]) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


class ClientPool:
    """
    Provides a per-thread (channel, stub) so threads reuse connections.
    """
    def __init__(self, target: str):
        self.target = target
        self.local = threading.local()
        self._channels: List[grpc.Channel] = []
        self._lock = threading.Lock()

    def get_stub(self) -> pb_grpc.OrchestratorServiceStub:
        stub = getattr(self.local, "stub", None)
        if stub is not None:
            return stub

        # Create one channel per worker thread
        channel = grpc.insecure_channel(self.target)
        stub = pb_grpc.OrchestratorServiceStub(channel)

        self.local.channel = channel
        self.local.stub = stub

        # Keep track so we can close them all at the end
        with self._lock:
            self._channels.append(channel)

        return stub

    def close(self) -> None:
        # grpc.Channel in Python supports close()
        with self._lock:
            chans = list(self._channels)
            self._channels.clear()
        for ch in chans:
            try:
                ch.close()
            except Exception:
                pass


def run_one(
    pool: ClientPool,
    timeout_s: float,
    args: argparse.Namespace,
    job_id: str,
) -> Sample:
    stub = pool.get_stub()
    req = build_request(args, job_id)

    t0 = time.perf_counter()
    try:
        resp = stub.RunSimulation(req, timeout=timeout_s)
        t1 = time.perf_counter()
        return Sample(
            ok=(resp.status == pb.JOB_OK),
            latency_ms=(t1 - t0) * 1000.0,
            status=int(resp.status),
            ber=float(resp.ber),
            err=None,
        )
    except grpc.RpcError as e:
        t1 = time.perf_counter()
        details = ""
        try:
            details = e.details() or ""
        except Exception:
            details = ""
        return Sample(
            ok=False,
            latency_ms=(t1 - t0) * 1000.0,
            status=None,
            ber=None,
            err=f"{e.code().name}: {details}".strip(),
        )
    except Exception as e:
        t1 = time.perf_counter()
        return Sample(
            ok=False,
            latency_ms=(t1 - t0) * 1000.0,
            status=None,
            ber=None,
            err=str(e),
        )


def main() -> None:
    p = argparse.ArgumentParser(description="CloudBER benchmark driver (end-to-end).")

    # Connectivity / run control
    p.add_argument("--target", default="127.0.0.1:50050", help="Orchestrator host:port")
    p.add_argument("--timeout", type=float, default=30.0, help="Per-RPC timeout (seconds)")
    p.add_argument("--requests", type=int, default=200, help="Number of requests")
    p.add_argument("--concurrency", type=int, default=10, help="Parallel workers")
    p.add_argument("--warmup", type=int, default=10, help="Warmup requests (not included in stats)")
    p.add_argument("--label", default="", help="Label written into CSV rows (e.g. micro_c10_bits1e5)")
    p.add_argument("--out", default="bench_results.csv", help="CSV output path")

    # Simulation config
    p.add_argument("--num-bits", type=int, default=10000)
    p.add_argument("--frame-size", type=int, default=1000)
    p.add_argument("--snr-db", type=float, default=30.0)

    # FEC / fault knobs
    p.add_argument("--fec", choices=sorted(FEC_MAP.keys()), default="none")
    p.add_argument("--fault", choices=sorted(FAULT_MODE_MAP.keys()), default="none")

    p.add_argument("--bitgen-seed", type=int, default=1, help="PRBS seed (if proto supports bitgen_seed)")

    p.add_argument("--fault-seed", type=int, default=1, help="Fault RNG seed (0 means derive from job_id in your logic)")
    p.add_argument("--flip-prob", type=float, default=0.0, help="RANDOM_FLIP probability per bit")
    p.add_argument("--drop-prob", type=float, default=0.0, help="DROP_FRAME probability per frame")
    p.add_argument("--burst-prob", type=float, default=0.0, help="BURST probability per frame")
    p.add_argument("--burst-len-bits", type=int, default=64, help="BURST length in bits")
    p.add_argument("--corrupt-prob", type=float, default=0.0, help="CORRUPT_PAYLOAD probability")
    p.add_argument("--truncate-prob", type=float, default=0.0, help="TRUNCATE probability (within CORRUPT_PAYLOAD mode)")

    args = p.parse_args()

    pool = ClientPool(args.target)

    # Warmup
    for i in range(max(0, args.warmup)):
        _ = run_one(pool, args.timeout, args, f"warmup-{i}-{uuid.uuid4().hex[:8]}")

    # Main run
    run_id = uuid.uuid4().hex[:12]
    start_wall = time.perf_counter()

    samples: List[Sample] = []

    with ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        futs = []
        for i in range(args.requests):
            job_id = f"{args.label or 'run'}-{run_id}-{i}"
            futs.append(ex.submit(run_one, pool, args.timeout, args, job_id))

        for fut in as_completed(futs):
            samples.append(fut.result())

    elapsed_s = time.perf_counter() - start_wall
    pool.close()

    ok_samples = [s for s in samples if s.ok]
    fail_samples = [s for s in samples if not s.ok]

    lat_ok = sorted([s.latency_ms for s in ok_samples])

    throughput_rps_all = (len(samples) / elapsed_s) if elapsed_s > 0 else 0.0
    throughput_rps_ok = (len(ok_samples) / elapsed_s) if elapsed_s > 0 else 0.0

    def safe_mean(vals: List[float]) -> float:
        return statistics.mean(vals) if vals else float("nan")

    print("\n=== Benchmark Summary ===")
    print(f"label: {args.label}")
    print(f"target: {args.target}")
    print(f"requests: {args.requests}")
    print(f"concurrency: {args.concurrency}")
    print(f"elapsed_s: {elapsed_s:.6f}")
    print(f"throughput_rps_all: {throughput_rps_all:.3f}")
    print(f"throughput_rps_ok:  {throughput_rps_ok:.3f}")
    print(f"ok: {len(ok_samples)}   fail: {len(fail_samples)}")
    print(f"fec: {args.fec}   fault: {args.fault}")
    print(f"num_bits: {args.num_bits}   frame_size: {args.frame_size}")

    if lat_ok:
        print("\n=== Latency (OK only) ms ===")
        print(f"mean: {safe_mean(lat_ok):.3f}")
        print(f"p50:  {percentile(lat_ok, 50):.3f}")
        print(f"p95:  {percentile(lat_ok, 95):.3f}")
        print(f"p99:  {percentile(lat_ok, 99):.3f}")
        print(f"max:  {lat_ok[-1]:.3f}")
    else:
        print("\n(No successful responses to compute latency stats)")

    if fail_samples:
        print("\n=== Failures (first 5) ===")
        for s in fail_samples[:5]:
            print(f"- {s.err} (latency {s.latency_ms:.2f} ms)")

    # CSV rows (one per request)
    rows: List[dict] = []
    for idx, s in enumerate(samples):
        rows.append(
            {
                "label": args.label,
                "run_id": run_id,
                "sample_index": idx,
                "target": args.target,
                "requests": args.requests,
                "concurrency": args.concurrency,
                "fec": args.fec,
                "fault": args.fault,
                "num_bits": args.num_bits,
                "frame_size": args.frame_size,
                "snr_db": args.snr_db,
                "bitgen_seed": args.bitgen_seed,
                "fault_seed": args.fault_seed,
                "flip_prob": args.flip_prob,
                "drop_prob": args.drop_prob,
                "burst_prob": args.burst_prob,
                "burst_len_bits": args.burst_len_bits,
                "corrupt_prob": args.corrupt_prob,
                "truncate_prob": args.truncate_prob,
                "ok": int(s.ok),
                "status": "" if s.status is None else int(s.status),
                "ber": "" if s.ber is None else float(s.ber),
                "latency_ms": round(s.latency_ms, 6),
                "err": "" if s.err is None else s.err,
                "elapsed_s_total": round(elapsed_s, 6),
                "throughput_rps_all": round(throughput_rps_all, 6),
                "throughput_rps_ok": round(throughput_rps_ok, 6),
            }
        )

    write_csv(args.out, rows)
    print(f"\nWrote CSV: {args.out}")


if __name__ == "__main__":
    main()