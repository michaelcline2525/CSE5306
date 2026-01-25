FROM golang:1.22 AS build
WORKDIR /src

RUN apt-get update && apt-get install -y --no-install-recommends protobuf-compiler && rm -rf /var/lib/apt/lists/*
RUN go install google.golang.org/protobuf/cmd/protoc-gen-go@v1.34.2
RUN go install google.golang.org/grpc/cmd/protoc-gen-go-grpc@v1.5.1
ENV PATH="/go/bin:${PATH}"

COPY go_client/go.mod ./go.mod
COPY go_client/go.sum ./go.sum
RUN go mod download

COPY go_client/main.go ./main.go
COPY proto ./proto

RUN protoc -I./proto \
  --go_out=. \
  --go-grpc_out=. \
  ./proto/ping.proto

RUN go build -o /out/go_client ./main.go

FROM gcr.io/distroless/base-debian12
WORKDIR /app
COPY --from=build /out/go_client /app/go_client
ENV TARGET=server:50051
ENV NAME=go-client
CMD ["/app/go_client"]