from common import cloudber_pb2 as pb


def _pack_bits_msb_first(bits) -> bytes:
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i // 8] |= (1 << (7 - (i % 8)))
    return bytes(out)


def _seed_to_prbs15_state(seed: int) -> int:
    state = seed & 0x7FFF
    if state == 0:
        state = 0x0001
    return state


def _prbs15_next_bit(state: int) -> tuple[int, int]:
    out_bit = (state >> 14) & 1
    b14 = (state >> 14) & 1
    b13 = (state >> 13) & 1
    feedback = b14 ^ b13
    state = ((state << 1) & 0x7FFF) | feedback
    return state, out_bit


def generate_bits_prbs15(sim: pb.SimulationRequest) -> tuple[list[pb.Frame], int]:
    num_bits = int(sim.num_bits)
    frame_size = int(sim.frame_size)

    # Seed source: if you added sim.bitgen_seed use it; otherwise fall back to job_id.
    seed = int(getattr(sim, "bitgen_seed", 0) or 0)
    if seed == 0:
        seed = sum(sim.job_id.encode("utf-8")) or 1

    state = _seed_to_prbs15_state(seed)

    frames: list[pb.Frame] = []
    generated = 0
    frame_index = 0

    while generated < num_bits:
        n = min(frame_size, num_bits - generated)
        bits = [0] * n
        for i in range(n):
            state, bit = _prbs15_next_bit(state)
            bits[i] = bit
        frames.append(pb.Frame(frame_index=frame_index, payload=_pack_bits_msb_first(bits)))
        generated += n
        frame_index += 1

    return frames, num_bits