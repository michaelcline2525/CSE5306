import os
import grpc

# Flat imports (this is correct)
import gen.ping_pb2 as ping_pb2
import gen.ping_pb2_grpc as ping_pb2_grpc


def main():
    target = os.environ.get("TARGET", "localhost:50051")
    name = os.environ.get("NAME", "python-client")

    with grpc.insecure_channel(target) as channel:
        stub = ping_pb2_grpc.PingServiceStub(channel)
        resp = stub.Ping(ping_pb2.PingRequest(name=name))

        print(resp.message)
        print(resp.server_lang)
        print(resp.server_time)


if __name__ == "__main__":
    main()
