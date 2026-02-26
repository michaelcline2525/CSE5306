from common import cloudber_pb2 as pb


def _get_data_bits_needed(sim: pb.SimulationRequest, frame_index: int) -> int:
    start = frame_index * int(sim.frame_size)
    remaining = int(sim.num_bits) - start
    if remaining <= 0:
        return 0
    return min(int(sim.frame_size), remaining)


def _get_bit(payload: bytes, bit_i: int) -> int:
    byte_i = bit_i // 8
    if byte_i >= len(payload):
        return 0
    b = payload[byte_i]
    shift = 7 - (bit_i % 8)
    return (b >> shift) & 1


def _pack_bits_msb_first(bits: list[int]) -> bytes:
    out = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        if bit:
            out[i // 8] |= (1 << (7 - (i % 8)))
    return bytes(out)


def _extract_bits(payload: bytes, n: int) -> list[int]:
    return [_get_bit(payload, i) for i in range(n)]


def _hamming74_correct_and_extract(code7: list[int]) -> list[int]:
    """
    Input: 7 bits [b1..b7] (0/1), even parity Hamming(7,4).
    Computes syndrome, flips 1 bit if needed, returns data bits [d1,d2,d3,d4].
    Positions:
      1=p1, 2=p2, 3=d1, 4=p4, 5=d2, 6=d3, 7=d4
    Syndrome bits:
      s1 = b1 ^ b3 ^ b5 ^ b7
      s2 = b2 ^ b3 ^ b6 ^ b7
      s4 = b4 ^ b5 ^ b6 ^ b7
      syndrome = s1*1 + s2*2 + s4*4
    """
    b = code7[:]  # copy
    s1 = b[0] ^ b[2] ^ b[4] ^ b[6]
    s2 = b[1] ^ b[2] ^ b[5] ^ b[6]
    s4 = b[3] ^ b[4] ^ b[5] ^ b[6]
    syndrome = (s1 * 1) + (s2 * 2) + (s4 * 4)

    if syndrome != 0 and 1 <= syndrome <= 7:
        idx = syndrome - 1
        b[idx] ^= 1  # correct single-bit error

    # Extract data bits
    return [b[2], b[4], b[5], b[6]]


def decode_frames(sim: pb.SimulationRequest, frames: list[pb.Frame]) -> list[pb.Frame]:
    if sim.fec_mode == pb.FEC_NONE:
        return frames

    if sim.fec_mode == pb.FEC_PARITY:
        out: list[pb.Frame] = []
        for fr in frames:
            n = _get_data_bits_needed(sim, fr.frame_index)
            if n <= 0:
                out.append(fr)
                continue

            needed_bits = n + 1
            avail_bits = len(fr.payload) * 8
            if avail_bits < needed_bits:
                continue  # drop

            data_bits = _extract_bits(fr.payload, n)
            parity_bit = _get_bit(fr.payload, n)

            parity = 0
            for b in data_bits:
                parity ^= b

            if parity != parity_bit:
                continue  # drop on parity fail

            out.append(pb.Frame(frame_index=fr.frame_index, payload=_pack_bits_msb_first(data_bits)))
        return out

    if sim.fec_mode == pb.FEC_HAMMING74:
        out: list[pb.Frame] = []
        for fr in frames:
            n = _get_data_bits_needed(sim, fr.frame_index)
            if n <= 0:
                out.append(fr)
                continue

            blocks = (n + 3) // 4
            needed_bits = blocks * 7
            avail_bits = len(fr.payload) * 8
            if avail_bits < needed_bits:
                continue  # truncated/corrupt -> drop

            coded_bits = _extract_bits(fr.payload, needed_bits)

            data_bits: list[int] = []
            for i in range(0, needed_bits, 7):
                code7 = coded_bits[i:i + 7]
                data_bits.extend(_hamming74_correct_and_extract(code7))

            # Remove padding from last nibble to restore exactly n bits
            data_bits = data_bits[:n]
            out.append(pb.Frame(frame_index=fr.frame_index, payload=_pack_bits_msb_first(data_bits)))
        return out

    raise ValueError("Unsupported fec_mode (only FEC_NONE, FEC_PARITY, FEC_HAMMING74 implemented)")