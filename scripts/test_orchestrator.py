import grpc
from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc


# Default workload settings
JOB_ID = "job0"
NUM_BITS = 10_000
FRAME_SIZE = 1024
SNR_DB = 10.0
BITGEN_SEED = 12345


def prompt_choice(title: str, options: dict[str, object]) -> str:
    print(f"\n=== {title} ===")
    keys = list(options.keys())
    for k in keys:
        print(f"  - {k}")

    while True:
        choice = input("Enter one of the options above: ").strip().lower()
        if choice in options:
            return choice
        print(f"Invalid choice: '{choice}'. Please choose one of: {keys}")


def build_fault_options() -> dict[str, pb.FaultProfile]:
    return {
        "none": pb.FaultProfile(mode=pb.FAULT_NONE, seed=123),
        "random_flip": pb.FaultProfile(mode=pb.RANDOM_FLIP, seed=123, flip_prob=0.01),
        "drop_frame": pb.FaultProfile(mode=pb.DROP_FRAME, seed=123, drop_frame_prob=0.3),
        "burst": pb.FaultProfile(mode=pb.BURST, seed=123, burst_prob=0.2, burst_len_bits=64),
        "corrupt": pb.FaultProfile(mode=pb.CORRUPT_PAYLOAD, seed=123, corrupt_payload_prob=0.2, truncate_prob=0.2),
    }


def main():
    fec_options = {
        "none": pb.FEC_NONE,
        "parity": pb.FEC_PARITY,
        "hamming74": pb.FEC_HAMMING74,
    }

    fault_options = build_fault_options()

    fec_choice = prompt_choice("FEC modes", fec_options)
    fault_choice = prompt_choice("Fault injection profiles", fault_options)

    req = pb.SimulationRequest(
        job_id=JOB_ID,
        num_bits=NUM_BITS,
        frame_size=FRAME_SIZE,
        snr_db=SNR_DB,
        fec_mode=fec_options[fec_choice],
        fault_profile=fault_options[fault_choice],
        bitgen_seed=BITGEN_SEED,
)

    ch = grpc.insecure_channel("localhost:50050")
    stub = pb_grpc.OrchestratorServiceStub(ch)

    print("\nRunning simulation...\n")
    resp = stub.RunSimulation(req, timeout=15)

    print("=== Result ===")
    print("status:", resp.status)
    print("tx_bits_total:", resp.tx_bits_total)
    print("rx_bits_total:", resp.rx_bits_total)
    print("frames_total:", resp.frames_total)
    print("frames_dropped:", resp.frames_dropped)
    print("bit_errors:", resp.bit_errors)
    print("ber:", resp.ber)
    if resp.failure_reason:
        print("failure_reason:", resp.failure_reason)

    print("\n=== Timings ===")
    for t in resp.stage_timings:
        print(f"{t.stage_name}: {t.latency_ms:.2f} ms")
    print("total:", resp.total_latency_ms, "ms")


if __name__ == "__main__":
    main()