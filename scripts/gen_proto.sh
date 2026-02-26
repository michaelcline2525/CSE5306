#!/usr/bin/env bash
set -euo pipefail

# Always run relative to the Project2 root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

PROTO_DIR="$ROOT_DIR/proto"
PROTO_FILE="$PROTO_DIR/cloudber.proto"
OUT_DIR="$ROOT_DIR/common"

echo "ROOT_DIR:   $ROOT_DIR"
echo "PROTO_FILE: $PROTO_FILE"
echo "OUT_DIR:    $OUT_DIR"

if [[ ! -f "$PROTO_FILE" ]]; then
  echo "ERROR: Proto file not found at: $PROTO_FILE"
  exit 1
fi

python -m pip install --upgrade pip
python -m pip install grpcio grpcio-tools

mkdir -p "$OUT_DIR"

python -m grpc_tools.protoc \
  -I "$PROTO_DIR" \
  --python_out="$OUT_DIR" \
  --grpc_python_out="$OUT_DIR" \
  "$PROTO_FILE"

# Ensure common is a package
if [[ ! -f "$OUT_DIR/__init__.py" ]]; then
  echo "# Generated gRPC/protobuf code package" > "$OUT_DIR/__init__.py"
fi

# Patch generated import so cloudber_pb2_grpc imports from the common package
python - << 'PY'
from pathlib import Path

p = Path("common/cloudber_pb2_grpc.py")
if not p.exists():
    raise SystemExit("ERROR: common/cloudber_pb2_grpc.py not found (did protoc run?)")

txt = p.read_text(encoding="utf-8")
txt2 = txt.replace(
    "import cloudber_pb2 as cloudber__pb2",
    "from common import cloudber_pb2 as cloudber__pb2",
)

if txt2 != txt:
    p.write_text(txt2, encoding="utf-8")
    print("Patched import in common/cloudber_pb2_grpc.py")
else:
    print("No patch needed in common/cloudber_pb2_grpc.py")
PY

echo "Generated:"
ls -la "$OUT_DIR" | grep cloudber || true