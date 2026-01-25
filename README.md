# Q3 – Polyglot gRPC Client–Server Implementation (Python + Go)

This project implements two gRPC server–client pairs using the same Protocol Buffer definition but different programming languages (Python and Go). All components are containerized using Docker, and either client can communicate with either server.

---

## File Structure

The following file structure shows all source files used in this project.  
Each file is uploaded individually to Canvas (not as a zip archive), following this organization.

```
proto/
- ping.proto

python_server/
- server.py
- reqs.txt
- Dockerfile

python_client/
- client.py
- reqs.txt
- Dockerfile

go_server/
- main.go
- go.mod
- go.sum
- Dockerfile

go_client/
- main.go
- go.mod
- go.sum
- Dockerfile

README.md
```

---

## Steps for Reconstructing the Project from Canvas Uploads

Because Canvas requires files to be uploaded individually, the following steps explain how to correctly rename and place files so the project builds and runs as intended.

### Python directories
- Copy `reqs.txt` into both `python_server` and `python_client`
- Rename `Dockerfile-1` to `Dockerfile` and place it in `python_client`
- Rename the Dockerfile intended for the Python server to `Dockerfile` and place it in `python_server`

### Go server directory
- Rename `Dockerfile-4` to `Dockerfile`
- Place it in the `go_server` directory
- Ensure the following files are present:
  - `main.go`
  - `go.mod`
  - `go.sum`

### Go client directory
- Rename `Dockerfile-5` to `Dockerfile`
- Place it in the `go_client` directory
- Rename `main-2.go` to `main.go`
- Place `main.go` in the `go_client` directory
- Copy `go.mod` and `go.sum` into `go_client`

### Final directory check
- python_server
  - server.py
  - reqs.txt
  - Dockerfile
- python_client
  - client.py
  - reqs.txt
  - Dockerfile
- go_server
  - main.go
  - go.mod
  - go.sum
  - Dockerfile
- go_client
  - main.go
  - go.mod
  - go.sum
  - Dockerfile

Once files are placed and renamed exactly as described, the Docker build and run commands below will work without modification.

---

## 1. How to Compile and Run the Program

All compilation and gRPC code generation are performed during Docker image builds. No local gRPC or protoc installation is required on the host machine.

### 1.1 Build the Docker Images

```bash
docker build -t python-server -f python_server/Dockerfile .
docker build -t python-client -f python_client/Dockerfile .
docker build -t go-server -f go_server/Dockerfile .
docker build -t go-client -f go_client/Dockerfile .
```

---

### 1.2 Create the Docker Network

```bash
docker network create grpcnet
```

---

### 1.3 Run the Program

#### Scenario 1: Python Client → Go Server

```bash
docker run --rm --name go-srv --network grpcnet -p 50051:50051 go-server
docker run --rm --network grpcnet -e TARGET=go-srv:50051 -e NAME="py->go" python-client
```

---

#### Scenario 2: Go Client → Python Server

```bash
docker run --rm --name py-srv --network grpcnet -p 50051:50051 python-server
docker run --rm --network grpcnet -e TARGET=py-srv:50051 -e NAME="go->py" go-client
```

---

## 2. Anything Unusual About the Solution

- A single shared gRPC proto file is used for all components
- gRPC code generation occurs during Docker image builds
- A Docker user-defined network is required for container name resolution

---

## 3. External References

- Docker Documentation: https://docs.docker.com
- gRPC Documentation: https://grpc.io/docs/what-is-grpc/introduction/
- Docker Hub Registry: https://hub.docker.com/repositories/clinerz
- Github: https://github.com/michaelcline2525/CSE5306/tree/Project1
