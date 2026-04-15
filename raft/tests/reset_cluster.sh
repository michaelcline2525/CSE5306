#!/usr/bin/env bash
set -e

docker-compose -f docker-compose.raft.yml down
docker-compose -f docker-compose.raft.yml up --build -d

echo "Waiting for Raft cluster to stabilize..."
sleep 8

docker-compose -f docker-compose.raft.yml ps