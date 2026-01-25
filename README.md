# Q3 – Polyglot gRPC Client–Server Implementation (Python + Go)

This project implements two gRPC server–client pairs using the same proto file but different programming languages (Python and Go). All components are containerized using Docker, and either client can communicate with either server.

---

## File Structure

The following file structure shows **all source files** used in this project.  
Each file is uploaded **individually** to Canvas (not as a zip archive), following this organization.

```
proto/
├── ping.proto

python_server/
├── server.py
├── reqs.txt
├── Dockerfile

python_client/
├── client.py
├── reqs.txt
├── Dockerfile

go_server/
├── main.go
├── go.mod
├── go.sum
├── Dockerfile

go_client/
├── main.go
├── go.mod
├── go.sum
├── Dockerfile

README.md
```

### File Descriptions
- `proto/ping.proto` – Shared gRPC service and message definition
- `python_server/server.py` – Python gRPC server implementation
- `python_client/client.py` – Python gRPC client implementation
- `go_server/main.go` – Go gRPC server implementation
- `go_client/main.go` – Go gRPC client implementation
- `reqs.txt` – Python dependencies for gRPC
- `go.mod` / `go.sum` – Go module and dependency files
- `Dockerfile` – Builds a Docker image for each server or client
- `README.md` – Instructions and explanation for the project

---

## 1. How to Compile and Run the Program

All compilation and gRPC code generation are performed during Docker image builds. No local gRPC or protoc installation is required on the host machine.

### 1.1 Build the Docker Images

From the project root directory (the directory containing `proto/`, `python_server/`, `python_client/`, `go_server/`, and `go_client/`), run:

```bash
docker build -t python-server -f python_server/Dockerfile .
docker build -t python-client -f python_client/Dockerfile .
docker build -t go-server -f go_server/Dockerfile .
docker build -t go-client -f go_client/Dockerfile .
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
docker network create grpcnet
```

---

### 1.3 Run the Program

Two execution scenarios are required to demonstrate cross-language communication.

---

#### Scenario 1: Python Client → Go Server

**Terminal 1 – Start the Go server:**
```bash
docker run --rm --name go-srv --network grpcnet -p 50051:50051 go-server
```

**Terminal 2 – Run the Python client:**
```bash
docker run --rm --network grpcnet -e TARGET=go-srv:50051 -e NAME="py->go" python-client
```

Successful execution shows the server language as `go`.

---

#### Scenario 2: Go Client → Python Server

**Terminal 1 – Start the Python server:**
```bash
docker run --rm --name py-srv --network grpcnet -p 50051:50051 python-server
```

**Terminal 2 – Run the Go client:**
```bash
docker run --rm --network grpcnet -e TARGET=py-srv:50051 -e NAME="go->py" go-client
```

Successful execution shows the server language as `python`.

---

## 2. Anything Unusual About the Solution

- A single shared gRPC proto file (`proto/ping.proto`) is used for all four components.
- Python and Go generate gRPC code differently:
  - Python generates flat modules (`ping_pb2.py`, `ping_pb2_grpc.py`), so Docker images set `PYTHONPATH=/app:/app/gen` to ensure imports resolve correctly.
  - Go uses the `go_package` option to generate code under `gen/ping/v1`.
- gRPC code generation occurs during Docker image builds, not at runtime.
- A Docker user-defined network (`grpcnet`) is required to allow containers to communicate by name.
