FROM python:3.11-slim

WORKDIR /app

# Install deps
COPY python_client/reqs.txt ./reqs.txt
RUN pip install --no-cache-dir -r reqs.txt

# Copy proto + generate python stubs into /app/gen
COPY proto ./proto
RUN mkdir -p gen
RUN python -m grpc_tools.protoc \
    -I./proto \
    --python_out=./gen \
    --grpc_python_out=./gen \
    ./proto/ping.proto

# Make gen a package, and make generated flat modules importable
RUN touch gen/__init__.py
ENV PYTHONPATH=/app:/app/gen

# Copy client code
COPY python_client/client.py ./client.py

# Defaults (can be overridden at runtime)
ENV TARGET=server:50051
ENV NAME=python-client

CMD ["python", "client.py"]
