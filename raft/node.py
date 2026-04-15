import os
import sys
import time
import grpc
import random
import logging
import threading
from concurrent import futures

sys.path.append("/app/stubs")

import raft_pb2
import raft_pb2_grpc


HEARTBEAT_INTERVAL = 1.0
ELECTION_TIMEOUT_MIN = 1.5
ELECTION_TIMEOUT_MAX = 3.0


logging.basicConfig(
    level=logging.INFO,
    format="[%(name)s] %(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)


class RaftNode(raft_pb2_grpc.RaftServiceServicer):
    def __init__(self, node_id: str, peers: list[str], port: int):
        self.node_id = node_id
        self.peers = peers
        self.port = port
        self.logger = logging.getLogger(node_id)

        self.lock = threading.RLock()

        # Election state
        self.current_term = 0
        self.voted_for = None
        self.role = "follower"
        self.leader_id = None

        self.last_heartbeat_time = time.time()
        self.election_timeout = self._new_election_timeout()

        # Replication state
        self.log = []
        self.commit_index = 0
        self.state_machine = {}
        self.last_applied = 0

        self.server = None
        self.stop_event = threading.Event()
        self.election_in_progress = False

    # ──────────────────────────────────────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────────────────────────────────────
    def _new_election_timeout(self) -> float:
        return random.uniform(ELECTION_TIMEOUT_MIN, ELECTION_TIMEOUT_MAX)

    def _reset_election_timer(self):
        self.last_heartbeat_time = time.time()
        self.election_timeout = self._new_election_timeout()

    def _become_follower(self, term: int, leader_id: str | None = None):
        self.current_term = term
        self.role = "follower"
        self.voted_for = None
        self.leader_id = leader_id
        self._reset_election_timer()
        self.election_in_progress = False
        self.logger.info(f"Node {self.node_id} became FOLLOWER for term {self.current_term}")

    def _become_candidate(self):
        self.current_term += 1
        self.role = "candidate"
        self.voted_for = self.node_id
        self.leader_id = None
        self._reset_election_timer()
        self.logger.info(f"Node {self.node_id} became CANDIDATE for term {self.current_term}")

    def _become_leader(self):
        self.role = "leader"
        self.leader_id = self.node_id
        self.election_in_progress = False
        self.logger.info(f"Node {self.node_id} became LEADER for term {self.current_term}")

    def _leader_addr(self) -> str | None:
        if not self.leader_id:
            return None
        mapping = {
            "node1": "raft1:6000",
            "node2": "raft2:6000",
            "node3": "raft3:6000",
            "node4": "raft4:6000",
            "node5": "raft5:6000",
        }
        return mapping.get(self.leader_id)

    def _log_copy(self):
        return [
            raft_pb2.LogEntry(index=e.index, term=e.term, operation=e.operation)
            for e in self.log
        ]

    def _apply_entry(self, entry: raft_pb2.LogEntry):
        op = entry.operation.strip()
        if not op.startswith("SET "):
            self.logger.info(f"Node {self.node_id} ignoring unsupported operation: {op}")
            return

        payload = op[4:].strip()
        if "=" not in payload:
            self.logger.info(f"Node {self.node_id} ignoring malformed operation: {op}")
            return

        key, value = payload.split("=", 1)
        key = key.strip()
        value = value.strip()
        self.state_machine[key] = value
        self.logger.info(
            f"Node {self.node_id} applied log index {entry.index}: "
            f"{entry.operation} -> state[{key}]={value}"
        )

    def _apply_committed_entries(self):
        while self.last_applied < self.commit_index and self.last_applied < len(self.log):
            entry = self.log[self.last_applied]
            self._apply_entry(entry)
            self.last_applied += 1

    # ──────────────────────────────────────────────────────────────────────────
    # RPCs
    # ──────────────────────────────────────────────────────────────────────────
    def RequestVote(self, request, context):
        with self.lock:
            self.logger.info(
                f"Node {self.node_id} runs RPC RequestVote called by Node {request.candidate_id}"
            )

            if request.term < self.current_term:
                return raft_pb2.RequestVoteResponse(
                    node_id=self.node_id,
                    term=self.current_term,
                    vote_granted=False,
                )

            if request.term > self.current_term:
                self._become_follower(request.term)

            vote_granted = False
            if self.voted_for is None or self.voted_for == request.candidate_id:
                self.voted_for = request.candidate_id
                vote_granted = True
                self._reset_election_timer()

            return raft_pb2.RequestVoteResponse(
                node_id=self.node_id,
                term=self.current_term,
                vote_granted=vote_granted,
            )

    def AppendEntries(self, request, context):
        with self.lock:
            self.logger.info(
                f"Node {self.node_id} runs RPC AppendEntries called by Node {request.leader_id}"
            )

            if request.term < self.current_term:
                return raft_pb2.AppendEntriesResponse(
                    node_id=self.node_id,
                    term=self.current_term,
                    success=False,
                )

            if request.term > self.current_term:
                self._become_follower(request.term, leader_id=request.leader_id)
            else:
                self.role = "follower"
                self.leader_id = request.leader_id
                self._reset_election_timer()
                self.election_in_progress = False

            self.log = [
                raft_pb2.LogEntry(index=e.index, term=e.term, operation=e.operation)
                for e in request.entries
            ]
            self.commit_index = min(request.commit_index, len(self.log))
            self._apply_committed_entries()

            return raft_pb2.AppendEntriesResponse(
                node_id=self.node_id,
                term=self.current_term,
                success=True,
            )

    def ClientRequest(self, request, context):
        with self.lock:
            self.logger.info(
                f"Node {self.node_id} runs RPC ClientRequest called by Node {request.client_id}"
            )

            if self.role != "leader":
                leader_addr = self._leader_addr()
                if not leader_addr:
                    return raft_pb2.ClientRequestResponse(
                        node_id=self.node_id,
                        success=False,
                        message="No leader known yet",
                        leader_id=self.leader_id or "",
                    )
            else:
                leader_addr = None

        if leader_addr:
            try:
                self.logger.info(
                    f"Node {self.node_id} sends RPC ClientRequest to Node {leader_addr}"
                )
                channel = grpc.insecure_channel(leader_addr)
                stub = raft_pb2_grpc.RaftServiceStub(channel)
                return stub.ClientRequest(request, timeout=5)
            except grpc.RpcError as e:
                return raft_pb2.ClientRequestResponse(
                    node_id=self.node_id,
                    success=False,
                    message=f"Forwarding failed: {e.details()}",
                    leader_id=self.leader_id or "",
                )

        with self.lock:
            new_index = len(self.log) + 1
            entry = raft_pb2.LogEntry(
                index=new_index,
                term=self.current_term,
                operation=request.operation,
            )
            self.log.append(entry)
            self.logger.info(
                f"Node {self.node_id} appended log entry "
                f"(index={entry.index}, term={entry.term}, op={entry.operation})"
            )

            term = self.current_term
            log_copy = self._log_copy()
            current_commit = self.commit_index

        success_count = 1
        majority = (len(self.peers) + 1) // 2 + 1

        for peer in self.peers:
            response = self._send_append_entries(peer, term, log_copy, current_commit)
            if response is None:
                continue

            with self.lock:
                if response.term > self.current_term:
                    self._become_follower(response.term)
                    return raft_pb2.ClientRequestResponse(
                        node_id=self.node_id,
                        success=False,
                        message="Stepped down due to higher term",
                        leader_id=self.leader_id or "",
                    )

            if response.success:
                success_count += 1

        with self.lock:
            if self.role != "leader":
                return raft_pb2.ClientRequestResponse(
                    node_id=self.node_id,
                    success=False,
                    message="No longer leader",
                    leader_id=self.leader_id or "",
                )

            if success_count >= majority:
                self.commit_index = len(self.log)
                self._apply_committed_entries()

                log_copy = self._log_copy()
                for peer in self.peers:
                    self._send_append_entries(peer, self.current_term, log_copy, self.commit_index)

                return raft_pb2.ClientRequestResponse(
                    node_id=self.node_id,
                    success=True,
                    message=f"Committed operation: {request.operation}",
                    leader_id=self.node_id,
                )

            return raft_pb2.ClientRequestResponse(
                node_id=self.node_id,
                success=False,
                message="Failed to reach majority for commit",
                leader_id=self.node_id,
            )

    # ──────────────────────────────────────────────────────────────────────────
    # Outbound RPC helpers
    # ──────────────────────────────────────────────────────────────────────────
    def _send_request_vote(self, peer: str, term: int) -> raft_pb2.RequestVoteResponse | None:
        try:
            self.logger.info(f"Node {self.node_id} sends RPC RequestVote to Node {peer}")
            channel = grpc.insecure_channel(peer)
            stub = raft_pb2_grpc.RaftServiceStub(channel)
            return stub.RequestVote(
                raft_pb2.RequestVoteRequest(
                    candidate_id=self.node_id,
                    term=term,
                ),
                timeout=0.5,
            )
        except grpc.RpcError as e:
            self.logger.warning(f"RequestVote to {peer} failed: {e.details()}")
            return None

    def _send_append_entries(
        self,
        peer: str,
        term: int,
        entries: list[raft_pb2.LogEntry],
        commit_index: int,
    ) -> raft_pb2.AppendEntriesResponse | None:
        try:
            self.logger.info(f"Node {self.node_id} sends RPC AppendEntries to Node {peer}")
            channel = grpc.insecure_channel(peer)
            stub = raft_pb2_grpc.RaftServiceStub(channel)
            return stub.AppendEntries(
                raft_pb2.AppendEntriesRequest(
                    leader_id=self.node_id,
                    term=term,
                    entries=entries,
                    commit_index=commit_index,
                ),
                timeout=0.5,
            )
        except grpc.RpcError as e:
            self.logger.warning(f"AppendEntries to {peer} failed: {e.details()}")
            return None

    # ──────────────────────────────────────────────────────────────────────────
    # Background loops
    # ──────────────────────────────────────────────────────────────────────────
    def _start_election(self):
        with self.lock:
            if self.election_in_progress or self.role == "leader":
                return
            self.election_in_progress = True
            self._become_candidate()
            election_term = self.current_term

        votes = 1
        majority = (len(self.peers) + 1) // 2 + 1

        for peer in self.peers:
            response = self._send_request_vote(peer, election_term)
            if response is None:
                continue

            with self.lock:
                if self.role != "candidate" or self.current_term != election_term:
                    self.election_in_progress = False
                    return

                if response.term > self.current_term:
                    self._become_follower(response.term)
                    return

                if response.vote_granted:
                    votes += 1

        with self.lock:
            if self.role == "candidate" and self.current_term == election_term and votes >= majority:
                self._become_leader()
            self.election_in_progress = False

    def _election_monitor(self):
        while not self.stop_event.is_set():
            time.sleep(0.1)
            with self.lock:
                if self.role == "leader" or self.election_in_progress:
                    continue

                elapsed = time.time() - self.last_heartbeat_time
                if elapsed >= self.election_timeout:
                    threading.Thread(target=self._start_election, daemon=True).start()

    def _heartbeat_loop(self):
        while not self.stop_event.is_set():
            time.sleep(HEARTBEAT_INTERVAL)
            with self.lock:
                if self.role != "leader":
                    continue
                current_term = self.current_term
                log_copy = self._log_copy()
                current_commit = self.commit_index

            for peer in self.peers:
                response = self._send_append_entries(peer, current_term, log_copy, current_commit)
                if response is None:
                    continue

                with self.lock:
                    if response.term > self.current_term:
                        self._become_follower(response.term)
                        break

    # ──────────────────────────────────────────────────────────────────────────
    # Server bootstrap
    # ──────────────────────────────────────────────────────────────────────────
    def serve(self):
        self.server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
        raft_pb2_grpc.add_RaftServiceServicer_to_server(self, self.server)
        self.server.add_insecure_port(f"[::]:{self.port}")
        self.server.start()
        self.logger.info(
            f"Node {self.node_id} started as FOLLOWER on port {self.port} "
            f"with election timeout {self.election_timeout:.2f}s"
        )

        threading.Thread(target=self._election_monitor, daemon=True).start()
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

        self.server.wait_for_termination()


def parse_peers(raw: str) -> list[str]:
    if not raw.strip():
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


if __name__ == "__main__":
    node_id = os.getenv("NODE_ID", "node1")
    port = int(os.getenv("RAFT_PORT", "6000"))
    peers = parse_peers(os.getenv("PEERS", ""))

    node = RaftNode(node_id=node_id, peers=peers, port=port)
    node.serve()