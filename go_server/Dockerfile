FROM golang:1.22 AS build

WORKDIR /src

RUN apt-get update && apt-get install -y --no-install-recommends protobuf-compiler && rm -rf /var/lib/apt/lists/*
RUN go install google.golang.org/protobuf/cmd/protoc-gen-go@v1.34.2
RUN go install google.golang.org/grpc/cmd/protoc-gen-go-grpc@v1.5.1

# Ensure protoc can find plugins
ENV PATH="/go/bin:${PATH}"

COPY go_server/go.mod ./go.mod
COPY go_server/go.sum ./go.sum
RUN go mod download

COPY go_server/main.go ./main.go
COPY proto ./proto

# Generate code into module root (should create gen/ping/v1)
RUN protoc -I./proto \
  --go_out=. \
  --go-grpc_out=. \
  ./proto/ping.proto

# Debug/verify generated output exists (keeps you from guessing)
RUN ls -R ./gen || true
RUN test -d ./gen/ping/v1

RUN go build -o /out/go_server .

FROM gcr.io/distroless/base-debian12
WORKDIR /app
COPY --from=build /out/go_server /app/go_server
EXPOSE 50051
CMD ["/app/go_server"]

