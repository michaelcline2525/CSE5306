import os
import sys
import logging

sys.path.append("/app/stubs")

import twopc_pb2
import twopc_pb2_grpc


class TwoPCParticipant(twopc_pb2_grpc.TwoPCVoteServiceServicer):
    def __init__(self, node_id: str, tx_store: dict):
        self.node_id = node_id
        self.tx_store = tx_store
        self.logger = logging.getLogger(node_id)

    def RequestVote(self, request, context):
        self.logger.info(
            f"Phase voting of Node {self.node_id} runs RPC RequestVote "
            f"called by Phase voting of Node {request.coordinator_id}"
        )

        decision, reason = self._decide_vote(request)

        self.tx_store[request.transaction_id] = {
            "experiment_id": request.experiment_id,
            "vote": self._decision_to_string(decision),
            "final": "PENDING" if decision == twopc_pb2.VOTE_COMMIT else "ABORTED",
        }

        self.logger.info(
            f"[2PC][{self.node_id}] tx={request.transaction_id}, "
            f"exp={request.experiment_id}, "
            f"decision={self._decision_to_string(decision)}, "
            f"reason={reason}"
        )

        return twopc_pb2.VoteResponse(
            node_id=self.node_id,
            decision=decision,
            reason=reason,
        )

    def _decide_vote(self, request):
        if not request.experiment_id:
            return twopc_pb2.VOTE_ABORT, "missing experiment_id"

        force_abort = os.getenv("FORCE_ABORT", "false").lower() == "true"
        if force_abort:
            return twopc_pb2.VOTE_ABORT, f"{self.node_id} forced to abort by env"

        return twopc_pb2.VOTE_COMMIT, f"{self.node_id} ready to prepare"

    @staticmethod
    def _decision_to_string(decision: int) -> str:
        if decision == twopc_pb2.VOTE_COMMIT:
            return "COMMIT"
        if decision == twopc_pb2.VOTE_ABORT:
            return "ABORT"
        return "UNKNOWN"