import time
from concurrent import futures
from datetime import datetime, timezone

import grpc

import gen.ping_pb2 as ping_pb2
import gen.ping_pb2_grpc as ping_pb2_grpc


class PingService(ping_pb2_grpc.PingServiceServicer):
    def Ping(self, request, context):
        now = datetime.now(timezone.utc).isoformat()
        return ping_pb2.PingReply(
            message=f"Hello {request.name} from PYTHON server",
            server_lang="python",
            server_time=now,
        )


def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    ping_pb2_grpc.add_PingServiceServicer_to_server(PingService(), server)

    server.add_insecure_port("[::]:50051")
    server.start()
    print("[python_server] listening on port 50051", flush=True)

    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()
