#!/usr/bin/env bash
set -e

bash raft/tests/reset_cluster.sh

echo "Stopping follower raft2"
docker-compose -f docker-compose.raft.yml stop raft2
echo "Waiting for cluster to stabilize after follower failure..."
sleep 5

echo "Sending request through raft3"
sleep 2
docker-compose -f docker-compose.raft.yml exec raft1 python raft/client.py raft3:6000 client1 "SET y=9"

echo "Check logs for successful replication among remaining nodes:"
echo "docker-compose -f docker-compose.raft.yml logs | grep 'applied log index'"