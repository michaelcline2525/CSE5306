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


def _hamming74_encode_nibble(d1: int, d2: int, d3: int, d4: int) -> list[int]:
    """
    Hamming(7,4), even parity. Positions 1..7:
      1=p1, 2=p2, 3=d1, 4=p4, 5=d2, 6=d3, 7=d4
    Parity checks:
      p1 covers 1,3,5,7  => p1 = d1 ^ d2 ^ d4
      p2 covers 2,3,6,7  => p2 = d1 ^ d3 ^ d4
      p4 covers 4,5,6,7  => p4 = d2 ^ d3 ^ d4
    """
    p1 = d1 ^ d2 ^ d4
    p2 = d1 ^ d3 ^ d4
    p4 = d2 ^ d3 ^ d4
    return [p1, p2, d1, p4, d2, d3, d4]


def encode_frames(sim: pb.SimulationRequest, frames: list[pb.Frame]) -> list[pb.Frame]:
    if sim.fec_mode == pb.FEC_NONE:
        return frames

    if sim.fec_mode == pb.FEC_PARITY:
        out: list[pb.Frame] = []
        for fr in frames:
            n = _get_data_bits_needed(sim, fr.frame_index)
            if n <= 0:
                out.append(fr)
                continue

            data_bits = _extract_bits(fr.payload, n)
            parity = 0
            for b in data_bits:
                parity ^= b

            out.append(pb.Frame(frame_index=fr.frame_index, payload=_pack_bits_msb_first(data_bits + [parity])))
        return out

    if sim.fec_mode == pb.FEC_HAMMING74:
        out: list[pb.Frame] = []
        for fr in frames:
            n = _get_data_bits_needed(sim, fr.frame_index)
            if n <= 0:
                out.append(fr)
                continue

            data_bits = _extract_bits(fr.payload, n)
            coded: list[int] = []

            # Encode in 4-bit blocks; pad last nibble with zeros if needed.
            for i in range(0, n, 4):
                d = data_bits[i:i + 4]
                while len(d) < 4:
                    d.append(0)
                coded.extend(_hamming74_encode_nibble(d[0], d[1], d[2], d[3]))

            out.append(pb.Frame(frame_index=fr.frame_index, payload=_pack_bits_msb_first(coded)))
        return out

    raise ValueError("Unsupported fec_mode (only FEC_NONE, FEC_PARITY, FEC_HAMMING74 implemented)")