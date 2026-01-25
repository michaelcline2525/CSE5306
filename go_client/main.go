package main

import (
	"context"
	"log"
	"os"
	"time"

	"google.golang.org/grpc"

	pingv1 "cse5306/project1/gen/ping/v1"
)

func main() {
	target := os.Getenv("TARGET")
	if target == "" {
		target = "localhost:50051"
	}
	name := os.Getenv("NAME")
	if name == "" {
		name = "go-client"
	}

	log.Printf("[go_client] connecting to %s\n", target)
	conn, err := grpc.Dial(target, grpc.WithInsecure())
	if err != nil {
		log.Fatalf("dial: %v", err)
	}
	defer conn.Close()

	stub := pingv1.NewPingServiceClient(conn)
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	resp, err := stub.Ping(ctx, &pingv1.PingRequest{Name: name})
	if err != nil {
		log.Fatalf("ping: %v", err)
	}

	log.Printf("[go_client] response.message=%s\n", resp.GetMessage())
	log.Printf("[go_client] response.server_lang=%s\n", resp.GetServerLang())
	log.Printf("[go_client] response.server_time=%s\n", resp.GetServerTime())
}
