FROM python:3.11-slim

WORKDIR /app

# Install deps
COPY python_server/reqs.txt ./reqs.txt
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

# Copy server code
COPY python_server/server.py ./server.py

EXPOSE 50051
CMD ["python", "server.py"]

