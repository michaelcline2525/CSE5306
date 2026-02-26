import os
from concurrent import futures

import grpc
from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc
from .logic import analyze


class AnalyzerServicer(pb_grpc.AnalyzerServiceServicer):
    def Analyze(self, request: pb.AnalyzeRequest, context: grpc.ServicerContext) -> pb.AnalyzeResponse:
        sim = request.sim
        try:
            return analyze(
                sim=sim,
                tx_frames=list(request.tx_frames),
                rx_frames=list(request.rx_frames),
                frames_dropped=int(request.frames_dropped),
            )
        except Exception as e:
            # Be explicit: if something unexpected happens, fail the RPC.
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Analyzer error: {e}")
            return pb.AnalyzeResponse(status=pb.JOB_FAILED, failure_reason=str(e))


def serve() -> None:
    listen_addr = os.getenv("ANALYZER_LISTEN_ADDR", "0.0.0.0:50055")
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pb_grpc.add_AnalyzerServiceServicer_to_server(AnalyzerServicer(), server)
    server.add_insecure_port(listen_addr)
    server.start()
    print(f"[analyzer] listening on {listen_addr}", flush=True)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()