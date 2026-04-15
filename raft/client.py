import sys
import grpc

sys.path.append("/app/stubs")

import raft_pb2
import raft_pb2_grpc


def send_request(target: str, client_id: str, operation: str):
    channel = grpc.insecure_channel(target)
    stub = raft_pb2_grpc.RaftServiceStub(channel)

    response = stub.ClientRequest(
        raft_pb2.ClientRequestMessage(
            client_id=client_id,
            operation=operation,
        ),
        timeout=5,
    )

    print(f"Target:    {target}")
    print(f"Node:      {response.node_id}")
    print(f"Success:   {response.success}")
    print(f"Leader ID: {response.leader_id}")
    print(f"Message:   {response.message}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python /app/raft/client.py <target_host:port> <client_id> <operation>")
        print('Example: python /app/raft/client.py raft2:6000 client1 "SET x=5"')
        sys.exit(1)

    target = sys.argv[1]
    client_id = sys.argv[2]
    operation = sys.argv[3]

    send_request(target, client_id, operation)