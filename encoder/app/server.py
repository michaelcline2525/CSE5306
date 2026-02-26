import os
from concurrent import futures

import grpc
from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc
from .logic import encode_frames


class EncoderServicer(pb_grpc.EncoderServiceServicer):
    def Encode(self, request: pb.EncodeRequest, context: grpc.ServicerContext) -> pb.EncodeResponse:
        sim = request.sim

        try:
            out_frames = encode_frames(sim, list(request.frames))
        except ValueError as ve:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(str(ve))
            return pb.EncodeResponse()

        return pb.EncodeResponse(frames=out_frames)


def serve() -> None:
    listen_addr = os.getenv("ENCODER_LISTEN_ADDR", "0.0.0.0:50052")
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pb_grpc.add_EncoderServiceServicer_to_server(EncoderServicer(), server)
    server.add_insecure_port(listen_addr)
    server.start()
    print(f"[encoder] listening on {listen_addr}", flush=True)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()