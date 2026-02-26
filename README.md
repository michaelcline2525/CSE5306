# CloudBER -- Distributed Bit Error Rate Simulation Platform

## Overview

CloudBER is a distributed system that simulates a digital communication
pipeline and measures Bit Error Rate (BER) under configurable fault and
Forward Error Correction (FEC) conditions.

The system supports both:

-   Microservice architecture (6 containerized services communicating
    via gRPC)
-   Monolithic architecture (all logic executed inside a single
    container)

This project explores:

-   RPC communication models (gRPC)
-   Microservice vs monolithic trade-offs
-   Performance and scalability
-   Fault injection and error correction
-   Containerization with Docker
-   AI-assisted development workflows

------------------------------------------------------------------------

# System Architecture

## Microservice Mode (6 Nodes)

Client → Orchestrator → BitGen → Encoder → FaultInjector → Decoder →
Analyzer

Each service runs in its own Docker container and communicates via gRPC.

### Services

  Service         Responsibility
  --------------- --------------------------------------------
  BitGen          Generates deterministic PRBS15 bit streams
  Encoder         Applies FEC (None, Parity, Hamming(7,4))
  FaultInjector   Injects configurable channel faults
  Decoder         Attempts FEC decoding and correction
  Analyzer        Computes BER and frame statistics
  Orchestrator    Coordinates pipeline execution

------------------------------------------------------------------------

## Monolithic Mode

In monolithic mode:

-   The Orchestrator executes all logic locally
-   No internal gRPC calls occur
-   No inter-service network serialization

This mode is used for performance comparison.

------------------------------------------------------------------------

# Functional Requirements

1.  Deterministic bit generation using PRBS15 with configurable seed.
2.  Support for multiple FEC modes (None, Parity, Hamming(7,4)).
3.  Configurable fault injection (random flips, burst errors, frame
    drops, corruption).
4.  Frame-based encoding and decoding.
5.  BER computation and statistical reporting.
6.  Execution in both distributed and monolithic modes.
7.  Performance benchmarking and scalability evaluation.

------------------------------------------------------------------------

# Technology Stack

-   Python 3.11
-   gRPC
-   Protocol Buffers
-   Docker / Docker Compose
-   Pandas / Matplotlib (for plotting)
-   ThreadPoolExecutor (concurrency testing)

------------------------------------------------------------------------

# Project Structure

Project2/ │ ├── common/ ├── orchestrator/ ├── bitgen/ ├── encoder/ ├──
faultinjector/ ├── decoder/ ├── analyzer/ ├── proto/ │ └──
cloudber.proto ├── scripts/ │ ├── test_orchestrator.py │ ├── bench.py │
├── run_matrix.py │ └── plot_results.py ├── docker-compose.micro.yml ├──
docker-compose.mono.yml └── README.md

------------------------------------------------------------------------

# Setup Instructions

## Prerequisites

-   Python 3.11+
-   Docker Desktop
-   Git

Verify:

python --version\
docker --version

------------------------------------------------------------------------

# Running the System

## Microservice Mode

Start:

docker compose -p project2micro -f docker-compose.micro.yml up --build
-d

Test:

python -m scripts.test_orchestrator

Run benchmarks:

python -m scripts.run_matrix --mode micro --out results_all.csv

Stop:

docker compose -p project2micro -f docker-compose.micro.yml down

------------------------------------------------------------------------

## Monolithic Mode

Start:

docker compose -p project2mono -f docker-compose.mono.yml up --build -d

Benchmark:

python -m scripts.run_matrix --mode mono --out results_all.csv

Stop:

docker compose -p project2mono -f docker-compose.mono.yml down

------------------------------------------------------------------------

# Benchmarking

Example:

python -m scripts.bench\
--label micro_c10_bits100k\
--requests 200\
--concurrency 10\
--num-bits 100000\
--frame-size 1000\
--fec none\
--fault none

------------------------------------------------------------------------

# Generating Plots

python -m scripts.plot_results --csv results_all.csv

Generated:

-   throughput_vs_concurrency.png
-   p95_latency_vs_concurrency.png
-   latency_vs_payload.png

------------------------------------------------------------------------

# PRBS15 Details

Polynomial:

x\^15 + x\^14 + 1

Period:

2\^15 - 1 = 32767 bits

Properties:

-   Deterministic
-   Repeatable via seed
-   Balanced statistical distribution

------------------------------------------------------------------------

# FEC Modes

-   None
-   Parity
-   Hamming(7,4) -- Corrects 1-bit errors, detects 2-bit errors

------------------------------------------------------------------------

# Fault Injection Modes

-   NONE
-   RANDOM_FLIP
-   BURST
-   DROP_FRAME
-   CORRUPT_PAYLOAD

------------------------------------------------------------------------

# Micro vs Mono Trade-offs

## Microservices

Pros: - Modular - Independently scalable - Fault isolation

Cons: - RPC overhead - Serialization cost - Network latency

## Monolithic

Pros: - Lower latency - Higher throughput - Simpler deployment

Cons: - Less modular - Harder to scale across machines

------------------------------------------------------------------------

# AI Tool Usage

AI tools assisted in:

-   Architecture design
-   gRPC scaffolding
-   Debugging and Docker troubleshooting
-   Benchmarking automation
-   Plot generation

All generated code was manually validated and integrated.

------------------------------------------------------------------------

CloudBER Distributed Systems Project
