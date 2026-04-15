#!/usr/bin/env bash
set -e

bash raft/tests/reset_cluster.sh

echo "Stopping presumed leader after election stabilizes."
echo "Check logs first to identify leader if needed:"
echo "docker-compose -f docker-compose.raft.yml logs | grep 'became LEADER'"

sleep 3

# Example: stop raft4 if it is leader in that run
LEADER=$(bash raft/tests/detect_ldr.sh)

echo "Detected leader: $LEADER"
sleep 2
docker-compose -f docker-compose.raft.yml stop $LEADER

echo "Leader stopped. Watch logs for re-election:"
echo "docker-compose -f docker-compose.raft.yml logs | grep -E 'became CANDIDATE|became LEADER'"