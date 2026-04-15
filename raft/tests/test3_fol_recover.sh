#!/usr/bin/env bash
set -e

bash raft/tests/reset_cluster.sh

echo "Stopping follower raft3"
docker-compose -f docker-compose.raft.yml stop raft3

sleep 2

echo "Sending committed request while raft3 is down"
docker-compose -f docker-compose.raft.yml exec raft1 python raft/client.py raft2:6000 client1 "SET z=15"

sleep 2

echo "Restarting raft3"
docker-compose -f docker-compose.raft.yml start raft3

sleep 5

echo "Check raft3 logs for catch-up/apply:"
echo "docker-compose -f docker-compose.raft.yml logs raft3 | grep -E 'AppendEntries|applied log index'"