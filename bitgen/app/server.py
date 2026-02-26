import os
from concurrent import futures

import grpc

from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc
from .logic import generate_bits_prbs15


class BitGenServicer(pb_grpc.BitGenServiceServicer):
    def GenerateBits(self, request: pb.BitGenRequest, context: grpc.ServicerContext) -> pb.BitGenResponse:
        sim = request.sim

        # Keep basic validation at the service boundary
        if sim.num_bits <= 0:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details("num_bits must be > 0")
            return pb.BitGenResponse()

        if sim.frame_size <= 0:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details("frame_size must be > 0")
            return pb.BitGenResponse()

        frames, tx_bits_total = generate_bits_prbs15(sim)
        return pb.BitGenResponse(frames=frames, tx_bits_total=tx_bits_total)


def serve() -> None:
    listen_addr = os.getenv("BITGEN_LISTEN_ADDR", "0.0.0.0:50051")
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pb_grpc.add_BitGenServiceServicer_to_server(BitGenServicer(), server)
    server.add_insecure_port(listen_addr)
    server.start()
    print(f"[bitgen] listening on {listen_addr}", flush=True)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()