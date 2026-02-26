import os
from concurrent import futures

import grpc
from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc
from .logic import inject_faults


class FaultInjectorServicer(pb_grpc.FaultInjectorServiceServicer):
    def Inject(self, request: pb.FaultInjectRequest, context: grpc.ServicerContext) -> pb.FaultInjectResponse:
        sim = request.sim
        try:
            out_frames, dropped = inject_faults(sim, list(request.frames))
        except ValueError as ve:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(str(ve))
            return pb.FaultInjectResponse()
        return pb.FaultInjectResponse(frames=out_frames, frames_dropped=dropped)


def serve() -> None:
    listen_addr = os.getenv("FAULTINJECTOR_LISTEN_ADDR", "0.0.0.0:50053")
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pb_grpc.add_FaultInjectorServiceServicer_to_server(FaultInjectorServicer(), server)
    server.add_insecure_port(listen_addr)
    server.start()
    print(f"[faultinjector] listening on {listen_addr}", flush=True)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()