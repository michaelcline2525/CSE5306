from common import cloudber_pb2 as pb

MASK64 = (1 << 64) - 1


def _clamp01(x: float) -> float:
    if x < 0.0:
        return 0.0
    if x > 1.0:
        return 1.0
    return x


def _seed_from_sim(sim: pb.SimulationRequest) -> int:
    # Prefer explicitly provided fault seed
    seed = int(sim.fault_profile.seed) if sim.fault_profile.seed != 0 else 0
    if seed != 0:
        return seed & MASK64

    # Fallback deterministic seed from job_id
    s = sum(sim.job_id.encode("utf-8")) & MASK64
    return s if s != 0 else 88172645463393265


def _rng_next(x: int) -> int:
    # xorshift64*
    x &= MASK64
    x ^= (x >> 12) & MASK64
    x ^= (x << 25) & MASK64
    x ^= (x >> 27) & MASK64
    return (x * 2685821657736338717) & MASK64


def _rng_unit_double(x: int) -> tuple[int, float]:
    """
    Returns (new_state, u) where u in [0,1).
    Uses top 53 bits to create a double.
    """
    x = _rng_next(x)
    u = ((x >> 11) & ((1 << 53) - 1)) / float(1 << 53)
    return x, u


def _flip_bits_in_payload(payload: bytes, flip_prob: float, rng_state: int) -> tuple[bytes, int]:
    if flip_prob <= 0.0 or len(payload) == 0:
        return payload, rng_state
    if flip_prob >= 1.0:
        return bytes(b ^ 0xFF for b in payload), rng_state

    data = bytearray(payload)
    nbits = len(data) * 8

    for bit_i in range(nbits):
        rng_state, u = _rng_unit_double(rng_state)
        if u < flip_prob:
            byte_i = bit_i // 8
            bit_in_byte = 7 - (bit_i % 8)
            data[byte_i] ^= (1 << bit_in_byte)

    return bytes(data), rng_state


def _burst_flip(payload: bytes, burst_len_bits: int, rng_state: int) -> tuple[bytes, int]:
    if burst_len_bits <= 0 or len(payload) == 0:
        return payload, rng_state

    data = bytearray(payload)
    nbits = len(data) * 8
    if burst_len_bits >= nbits:
        return bytes(b ^ 0xFF for b in data), rng_state

    rng_state = _rng_next(rng_state)
    start = int(rng_state % (nbits - burst_len_bits + 1))

    for bit_i in range(start, start + burst_len_bits):
        byte_i = bit_i // 8
        bit_in_byte = 7 - (bit_i % 8)
        data[byte_i] ^= (1 << bit_in_byte)

    return bytes(data), rng_state


def _corrupt_payload(payload: bytes, corrupt_prob: float, truncate_prob: float, rng_state: int) -> tuple[bytes, int]:
    if len(payload) == 0:
        return payload, rng_state

    # Truncate?
    if truncate_prob > 0.0:
        rng_state, u = _rng_unit_double(rng_state)
        if u < truncate_prob:
            rng_state = _rng_next(rng_state)
            new_len = int(rng_state % len(payload))  # 0..len-1
            new_len = max(1, new_len)
            return payload[:new_len], rng_state

    # Corrupt bytes?
    if corrupt_prob > 0.0:
        rng_state, u = _rng_unit_double(rng_state)
        if u < corrupt_prob:
            data = bytearray(payload)
            rng_state = _rng_next(rng_state)
            k = 1 + (rng_state % 4)  # 1..4 bytes
            for _ in range(int(k)):
                rng_state = _rng_next(rng_state)
                idx = int(rng_state % len(data))
                rng_state = _rng_next(rng_state)
                data[idx] = int(rng_state & 0xFF)
            return bytes(data), rng_state

    return payload, rng_state


def inject_faults(sim: pb.SimulationRequest, frames: list[pb.Frame]) -> tuple[list[pb.Frame], int]:
    """
    Apply the configured fault model to frames.

    Returns:
      (frames_out, frames_dropped)

    Supported modes:
      FAULT_NONE, RANDOM_FLIP, DROP_FRAME, BURST, CORRUPT_PAYLOAD
    """
    fp = sim.fault_profile
    mode = fp.mode

    # Clamp probabilities to sane bounds
    flip_prob = _clamp01(fp.flip_prob)
    drop_prob = _clamp01(fp.drop_frame_prob)
    burst_prob = _clamp01(fp.burst_prob)
    corrupt_prob = _clamp01(fp.corrupt_payload_prob)
    truncate_prob = _clamp01(fp.truncate_prob)
    burst_len_bits = int(fp.burst_len_bits)

    rng_state = _seed_from_sim(sim)

    if mode == pb.FAULT_NONE:
        return frames, 0

    out_frames: list[pb.Frame] = []
    dropped = 0

    for fr in frames:
        # DROP_FRAME mode: drop entire frame with probability
        if mode == pb.DROP_FRAME:
            rng_state, u = _rng_unit_double(rng_state)
            if u < drop_prob:
                dropped += 1
                continue
            out_frames.append(fr)
            continue

        payload = fr.payload

        if mode == pb.RANDOM_FLIP:
            payload, rng_state = _flip_bits_in_payload(payload, flip_prob, rng_state)

        elif mode == pb.BURST:
            rng_state, u = _rng_unit_double(rng_state)
            if u < burst_prob:
                payload, rng_state = _burst_flip(payload, burst_len_bits, rng_state)

        elif mode == pb.CORRUPT_PAYLOAD:
            payload, rng_state = _corrupt_payload(payload, corrupt_prob, truncate_prob, rng_state)

        else:
            raise ValueError("Unsupported fault mode")

        out_frames.append(pb.Frame(frame_index=fr.frame_index, payload=payload))

    return out_frames, dropped