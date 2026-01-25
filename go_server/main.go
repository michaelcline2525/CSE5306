package main

import (
	"context"
	"fmt"
	"log"
	"net"
	"os"
	"time"

	"google.golang.org/grpc"

	pingv1 "cse5306/project1/gen/ping/v1"
)

type pingServer struct {
	pingv1.UnimplementedPingServiceServer
}

func (s *pingServer) Ping(ctx context.Context, req *pingv1.PingRequest) (*pingv1.PingReply, error) {
	now := time.Now().UTC().Format(time.RFC3339Nano)
	msg := fmt.Sprintf("Hello, %s! Reply from GO server at %s", req.GetName(), now)
	return &pingv1.PingReply{
		Message:    msg,
		ServerLang: "go",
		ServerTime: now,
	}, nil
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "50051"
	}

	lis, err := net.Listen("tcp", ":"+port)
	if err != nil {
		log.Fatalf("listen: %v", err)
	}

	s := grpc.NewServer()
	pingv1.RegisterPingServiceServer(s, &pingServer{})

	log.Printf("[go_server] listening on :%s\n", port)
	if err := s.Serve(lis); err != nil {
		log.Fatalf("serve: %v", err)
	}
}
