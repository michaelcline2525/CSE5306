# Project 3 Additions – 2PC & Raft Integration

This document describes the **additional functionality implemented for Project 3**, extending the base distributed RL system with:

- **Two-Phase Commit (2PC)** for distributed coordination
- **Raft consensus algorithm** for fault-tolerant leader election and log replication
- **Failure testing framework** for validating distributed behavior

---

This project was extended from: https://github.com/Ayesha049/CSE5306-Assignment2

# Overview of Additions

## 1. Two-Phase Commit (2PC)

A simplified 2PC protocol was integrated across system nodes to coordinate distributed actions.

### Phases Implemented

#### Voting Phase (Q1)
- Coordinator (N1 – Experiment Service) sends `RequestVote` RPC to all participants
- Participants respond with:
  - `COMMIT` if ready
  - `ABORT` otherwise

#### Decision Phase (Q2)
- Coordinator aggregates all votes:
  - If all `COMMIT` → sends `GLOBAL_COMMIT`
  - If any `ABORT` → sends `GLOBAL_ABORT`
- Participants finalize transaction accordingly

### Key Features

- gRPC-based communication between:
  - Coordinator ↔ Participants
  - Voting ↔ Decision phases (within same node)
- Standardized logging format for all RPCs:
  ```
  Phase <phase_name> of Node <node_id> sends RPC <rpc_name> to Phase <phase_name> of Node <node_id>
  ```
- Integrated directly into existing services without breaking original functionality

---

## 2. Raft Consensus Implementation

A standalone Raft cluster was implemented to support:

- Leader election (Q3)
- Log replication (Q4)

### Cluster Setup

- 5-node Raft cluster:
  - `raft1` → `raft5`
- Each node runs identical `node.py`
- Communication via gRPC

### Running Raft

```bash
docker-compose -f docker-compose.raft.yml up --build
```

---

## 3. Leader Election (Q3)

### Behavior

- All nodes start as **followers**
- If no heartbeat received within election timeout:
  - Node becomes **candidate**
  - Increments term
  - Sends `RequestVote` RPCs
- If majority votes received:
  - Node becomes **leader**
  - Begins sending `AppendEntries` (heartbeat)

### Timing Configuration

| Parameter | Value |
|----------|------|
| Heartbeat interval | 1 second |
| Election timeout | 1.5 – 3.0 seconds (randomized) |

### Key Properties

- Randomized election timeout prevents split votes
- Nodes step down if higher term observed
- Election stabilization achieved via:
  - proper timer resets
  - reduced RPC timeout latency

---

## 4. Log Replication (Q4)

### Workflow

1. Client sends request (`SET x=5`)
2. Leader:
   - Appends entry to log
   - Sends full log via `AppendEntries`
3. Followers:
   - Copy leader’s log
   - Apply committed entries
4. Leader commits after majority ACK

### State Machine

- Simple key-value store
- Supports:
  ```
  SET key=value
  ```

### Example Output

```
Node node4 appended log entry (index=1, term=1, op=SET x=5)
Node node2 applied log index 1: SET x=5 -> state[x]=5
```

### Key Guarantees

- Strong consistency across nodes
- Deterministic state replication
- Followers synchronize after downtime

---

## 5. Client Interface

A simple client was implemented to send operations to any node:

```bash
docker-compose -f docker-compose.raft.yml exec raft1   python raft/client.py raft2:6000 client1 "SET x=5"
```

### Features

- Can connect to **any node**
- Followers automatically **forward to leader**
- Returns:
  - success status
  - leader ID
  - commit message

---

## 6. Failure Testing Framework (Q5)

A set of scripts was created to simulate failure scenarios.

## Test Execution

Each test is fully self-contained:

```bash
bash raft/tests/test1_ldr_fail.sh
bash raft/tests/test2_fol_fail.sh
bash raft/tests/test3_fol_recover.sh
bash raft/tests/test4_fwd_to_ldr.sh
bash raft/tests/test5_no_maj.sh
```

Each script:
- resets cluster
- injects failure
- runs validation steps

---

## Implemented Test Cases

### 1. Leader Failure and Re-Election
- Leader node is stopped
- Remaining nodes elect a new leader

### 2. Follower Failure
- One follower is stopped
- System continues operation with majority

### 3. Follower Recovery
- Follower is stopped and restarted
- Node synchronizes via `AppendEntries`

### 4. Client Request to Follower
- Request sent to non-leader node
- Forwarded to leader and committed

### 5. No Majority Available
- Majority of nodes stopped
- System halts safely (no commit)

---

## Design Notes

### gRPC Communication
- All inter-node communication implemented via gRPC
- Separate proto definitions for:
  - 2PC (`twopc.proto`)
  - Raft (`raft.proto`)

### Docker Isolation
- Each Raft node runs in its own container
- Networked via Docker Compose
- Peer discovery handled via static configuration

### Logging
- Consistent logging across:
  - RPC calls
  - state transitions
  - log replication
- Designed for easy debugging and screenshot capture

---

## Summary

This project extends the base distributed RL system with:

- **2PC for distributed transaction coordination**
- **Raft for fault-tolerant consensus**
- **Automated failure testing for validation**

Together, these additions demonstrate:

- fault tolerance
- distributed agreement
- state consistency under failures
