import os
from concurrent import futures

import grpc
from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc
from .logic import decode_frames


class DecoderServicer(pb_grpc.DecoderServiceServicer):
    def Decode(self, request: pb.DecodeRequest, context: grpc.ServicerContext) -> pb.DecodeResponse:
        sim = request.sim

        try:
            out_frames = decode_frames(sim, list(request.frames))
        except ValueError as ve:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(str(ve))
            return pb.DecodeResponse()

        return pb.DecodeResponse(frames=out_frames)


def serve() -> None:
    listen_addr = os.getenv("DECODER_LISTEN_ADDR", "0.0.0.0:50054")
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pb_grpc.add_DecoderServiceServicer_to_server(DecoderServicer(), server)
    server.add_insecure_port(listen_addr)
    server.start()
    print(f"[decoder] listening on {listen_addr}", flush=True)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()