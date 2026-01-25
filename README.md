# Q3 – Polyglot gRPC Client–Server Implementation (Python + Go)

This project implements two gRPC server–client pairs using the same proto file but different programming languages (Python and Go). All components are containerized using Docker, and either client can communicate with either server.

---

## 1. How to Compile and Run the Program

All compilation and gRPC code generation are performed during Docker image builds. No local gRPC or protoc installation is required on the host machine.

### 1.1 Build the Docker Images

From the project root directory (the directory containing `proto/`, `python_server/`, `python_client/`, `go_server/`, and `go_client/`), run:

```bash
date; whoami; docker build -t python-server -f python_server/Dockerfile .
date; whoami; docker build -t python-client -f python_client/Dockerfile .
date; whoami; docker build -t go-server -f go_server/Dockerfile .
date; whoami; docker build -t go-client -f go_client/Dockerfile .
```

Each command builds one Docker image:
- `python-server`: Python gRPC server
- `python-client`: Python gRPC client
- `go-server`: Go gRPC server
- `go-client`: Go gRPC client

---

### 1.2 Create the Docker Network

A user-defined Docker network is required so containers can resolve each other by container name instead of IP address.

Create the network once:

```bash
date; whoami; docker network create grpcnet
```

---

### 1.3 Run the Program

Two execution scenarios are required to demonstrate cross-language communication.

---

#### Scenario 1: Python Client → Go Server

This scenario demonstrates a Python client communicating with a Go server.

**Terminal 1 – Start the Go server:**
```bash
date; whoami; docker run --rm --name go-srv --network grpcnet -p 50051:50051 go-server
```

**Terminal 2 – Run the Python client:**
```bash
date; whoami; docker run --rm --network grpcnet -e TARGET=go-srv:50051 -e NAME="py->go" python-client
```

Successful execution shows the server language as `go`.

---

#### Scenario 2: Go Client → Python Server

This scenario demonstrates a Go client communicating with a Python server.

**Terminal 1 – Start the Python server:**
```bash
date; whoami; docker run --rm --name py-srv --network grpcnet -p 50051:50051 python-server
```

**Terminal 2 – Run the Go client:**
```bash
date; whoami; docker run --rm --network grpcnet -e TARGET=py-srv:50051 -e NAME="go->py" go-client
```

Successful execution shows the server language as `python`.

---

## 2. Anything Unusual About the Solution

- A single shared gRPC proto file (`proto/ping.proto`) is used for all four components.
- Python and Go generate gRPC code differently:
  - Python generates flat modules (`ping_pb2.py`, `ping_pb2_grpc.py`), so the Docker images explicitly set `PYTHONPATH=/app:/app/gen` to ensure imports resolve correctly.
  - Go uses the `go_package` option to generate code under `gen/ping/v1`.
- gRPC code generation occurs during Docker image builds, not at runtime.
- A Docker user-defined network (`grpcnet`) is required to allow containers to communicate by name.

---

## 3. External Sources Referenced

- gRPC official documentation (general gRPC and protoc usage)
- Python `grpcio` and `grpcio-tools` documentation
- `protoc-gen-go` and `protoc-gen-go-grpc` documentation
- AI tool assistance (ChatGPT) for initial scaffolding, Dockerfile structure, and iterative debugging of gRPC code generation and containerization issues (details provided in the final report)
