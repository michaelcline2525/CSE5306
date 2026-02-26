from common import cloudber_pb2 as pb


def _get_bits_needed(sim: pb.SimulationRequest, frame_index: int) -> int:
    """
    How many meaningful DATA bits exist in TX frame frame_index (pre-FEC).
    Uses sim.num_bits and sim.frame_size to avoid counting padding bits.
    """
    start = frame_index * int(sim.frame_size)
    remaining = int(sim.num_bits) - start
    if remaining <= 0:
        return 0
    return min(int(sim.frame_size), remaining)


def _get_bit(payload: bytes, bit_i: int) -> int:
    """
    MSB-first bit order: bit 0 is payload[0] bit 7.
    """
    byte_i = bit_i // 8
    if byte_i >= len(payload):
        return 0
    b = payload[byte_i]
    shift = 7 - (bit_i % 8)
    return (b >> shift) & 1


def analyze(
    sim: pb.SimulationRequest,
    tx_frames: list[pb.Frame],
    rx_frames: list[pb.Frame],
    frames_dropped: int,
) -> pb.AnalyzeResponse:
    """
    Compute BER and related stats.

    Rules:
      - For each TX frame, compare to RX frame with same frame_index if present.
      - Compare only meaningful bits for that frame (based on num_bits/frame_size).
      - If RX frame is missing: count all meaningful bits as errors (strict).
      - If RX payload is truncated: compare available bits, count missing bits as errors.
      - rx_bits_total counts the number of bits actually compared (available in RX).
    """
    rx_map = {fr.frame_index: fr for fr in rx_frames}

    tx_bits_total = int(sim.num_bits)
    rx_bits_total = 0
    bit_errors = 0

    frames_total = len(tx_frames)
    duplicates_discarded = 0 

    for tx_fr in tx_frames:
        nbits = _get_bits_needed(sim, tx_fr.frame_index)
        if nbits <= 0:
            continue

        rx_fr = rx_map.get(tx_fr.frame_index)
        if rx_fr is None:
            bit_errors += nbits
            continue

        tx_payload = tx_fr.payload
        rx_payload = rx_fr.payload

        rx_avail_bits = len(rx_payload) * 8
        compare_bits = min(nbits, rx_avail_bits)

        for i in range(compare_bits):
            if _get_bit(tx_payload, i) != _get_bit(rx_payload, i):
                bit_errors += 1

        if compare_bits < nbits:
            bit_errors += (nbits - compare_bits)

        rx_bits_total += compare_bits

    ber = (bit_errors / tx_bits_total) if tx_bits_total > 0 else 0.0

    return pb.AnalyzeResponse(
        job_id=sim.job_id,
        tx_bits_total=tx_bits_total,
        rx_bits_total=rx_bits_total,
        bit_errors=bit_errors,
        ber=ber,
        frames_total=frames_total,
        frames_dropped=int(frames_dropped),
        duplicates_discarded=duplicates_discarded,
        status=pb.JOB_OK,
        failure_reason="",
    )