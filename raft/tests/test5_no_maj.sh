#!/usr/bin/env bash
set -e

bash raft/tests/reset_cluster.sh

echo "Stopping three nodes to remove majority"
docker-compose -f docker-compose.raft.yml stop raft3 raft4 raft5

sleep 2

echo "Sending request with no majority available"
docker-compose -f docker-compose.raft.yml exec raft1 python raft/client.py raft2:6000 client1 "SET fail=1" || true

echo "Check logs and client output. Request should fail to commit."