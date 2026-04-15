import sys
import logging
import grpc

sys.path.append("/app/stubs")

import twopc_pb2
import twopc_pb2_grpc


class TwoPCDecisionParticipant(twopc_pb2_grpc.TwoPCDecisionServiceServicer):
    def __init__(self, node_id: str, tx_store: dict, local_addr: str):
        self.node_id = node_id
        self.tx_store = tx_store
        self.local_addr = local_addr
        self.logger = logging.getLogger(node_id)

    def SendDecision(self, request, context):
        self.logger.info(
            f"Phase decision of Node {self.node_id} runs RPC SendDecision "
            f"called by Phase decision of Node {request.coordinator_id}"
        )

        self.logger.info(
            f"Phase decision of Node {self.node_id} sends RPC FinalizeLocalDecision "
            f"to Phase decision of Node {self.node_id}"
        )

        channel = grpc.insecure_channel(self.local_addr)
        stub = twopc_pb2_grpc.TwoPCDecisionServiceStub(channel)
        response = stub.FinalizeLocalDecision(request, timeout=5)
        return response

    def FinalizeLocalDecision(self, request, context):
        self.logger.info(
            f"Phase decision of Node {self.node_id} runs RPC FinalizeLocalDecision "
            f"called by Phase decision of Node {self.node_id}"
        )

        tx = self.tx_store.get(request.transaction_id)
        if tx is None:
            self.tx_store[request.transaction_id] = {
                "experiment_id": request.experiment_id,
                "vote": "UNKNOWN",
                "final": self._global_to_string(request.decision),
            }
        else:
            tx["final"] = self._global_to_string(request.decision)

        msg = (
            f"Transaction {request.transaction_id} finalized as "
            f"{self._global_to_string(request.decision)} on {self.node_id}"
        )
        self.logger.info(f"[2PC][{self.node_id}] {msg}")

        return twopc_pb2.DecisionResponse(
            node_id=self.node_id,
            ok=True,
            message=msg,
        )

    @staticmethod
    def _global_to_string(decision: int) -> str:
        if decision == twopc_pb2.GLOBAL_COMMIT:
            return "COMMITTED"
        if decision == twopc_pb2.GLOBAL_ABORT:
            return "ABORTED"
        return "UNKNOWN"