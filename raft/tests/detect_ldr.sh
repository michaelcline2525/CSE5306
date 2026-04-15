#!/usr/bin/env bash

LINE=$(docker-compose -f docker-compose.raft.yml logs 2>/dev/null | \
grep "became LEADER" | tail -n 1)

NODE=$(echo "$LINE" | grep -o "node[0-9]")

# convert nodeX → raftX
echo "$NODE" | sed 's/node/raft/'