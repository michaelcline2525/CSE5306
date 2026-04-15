#!/usr/bin/env bash
set -e

bash raft/tests/reset_cluster.sh

echo "Sending request to raft2 (may be follower)"
sleep 2
docker-compose -f docker-compose.raft.yml exec raft1 python raft/client.py raft2:6000 client1 "SET x=5"

echo "Check leader logs for ClientRequest and append:"
echo "docker-compose -f docker-compose.raft.yml logs | grep -E 'ClientRequest|appended log entry|applied log index'"