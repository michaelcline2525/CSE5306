#!/bin/bash
# Compile all proto files from protos/ into stubs/
# Run from the project root: bash compile_proto.sh

set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
STUBS="$ROOT/stubs"

mkdir -p "$STUBS"

echo "=== Compiling proto files ==="
echo "Root: $ROOT"
echo "Output: $STUBS"
echo ""

python3 -m grpc_tools.protoc \
  -I"$ROOT/protos" \
  -I"$ROOT/raft" \
  --python_out="$STUBS" \
  --grpc_python_out="$STUBS" \
  "$ROOT/protos/common.proto" \
  "$ROOT/protos/analytics.proto" \
  "$ROOT/protos/buffer.proto" \
  "$ROOT/protos/environment.proto" \
  "$ROOT/protos/experiment.proto" \
  "$ROOT/protos/learner.proto" \
  "$ROOT/protos/policy.proto" \
  "$ROOT/protos/twopc.proto" \
  "$ROOT/raft/raft.proto"

echo ""
echo "=== Done. Generated stubs: ==="
ls "$STUBS"/*.py 2>/dev/null | xargs -I{} basename {}