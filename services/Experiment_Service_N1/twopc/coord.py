import grpc
import logging
import sys

sys.path.append("/app/stubs")

import twopc_pb2
import twopc_pb2_grpc

logger = logging.getLogger("N1-Experiment")

PARTICIPANTS = {
    "N2": "environment:50050",
    "N3": "buffer:50051",
    "N4": "learner:50054",
    "N5": "policy:50056",
}


class TwoPCCoordinator:
    def __init__(self, node_id: str = "N1"):
        self.node_id = node_id

    def run_2pc(self, transaction_id: str, experiment_id: str) -> bool:
        """
        Full Q2 2PC flow:
        1. voting phase
        2. global decision phase
        3. return True only if GLOBAL_COMMIT
        """
        votes = self.start_vote(
            transaction_id=transaction_id,
            experiment_id=experiment_id,
        )

        all_commit = all(
            resp is not None and resp.decision == twopc_pb2.VOTE_COMMIT
            for resp in votes.values()
        )

        global_decision = (
            twopc_pb2.GLOBAL_COMMIT if all_commit else twopc_pb2.GLOBAL_ABORT
        )

        self.send_global_decision(
            transaction_id=transaction_id,
            experiment_id=experiment_id,
            decision=global_decision,
        )

        return global_decision == twopc_pb2.GLOBAL_COMMIT

    def start_vote(self, transaction_id: str, experiment_id: str) -> dict:
        logger.info(
            f"[2PC][{self.node_id}] Starting vote phase for "
            f"tx={transaction_id}, exp={experiment_id}"
        )

        results = {}

        request = twopc_pb2.VoteRequest(
            transaction_id=transaction_id,
            experiment_id=experiment_id,
            coordinator_id=self.node_id,
            requested_action="START_EXPERIMENT",
        )

        for participant_id, addr in PARTICIPANTS.items():
            try:
                logger.info(
                    f"Phase voting of Node {self.node_id} sends RPC RequestVote "
                    f"to Phase voting of Node {participant_id}"
                )

                channel = grpc.insecure_channel(addr)
                stub = twopc_pb2_grpc.TwoPCVoteServiceStub(channel)
                response = stub.RequestVote(request, timeout=5)

                results[participant_id] = response

                logger.info(
                    f"[2PC][{self.node_id}] Vote from {participant_id}: "
                    f"{self._vote_to_string(response.decision)} ({response.reason})"
                )

            except grpc.RpcError as e:
                logger.error(
                    f"[2PC][{self.node_id}] Vote request to {participant_id} failed: "
                    f"{e.details()}"
                )
                results[participant_id] = None

        logger.info(f"[2PC][{self.node_id}] Vote summary for tx={transaction_id}:")
        for participant_id in PARTICIPANTS:
            resp = results.get(participant_id)
            if resp is None:
                logger.info(f"    {participant_id} -> NO RESPONSE / TREATED AS ABORT")
            else:
                logger.info(
                    f"    {participant_id} -> "
                    f"{self._vote_to_string(resp.decision)} ({resp.reason})"
                )

        return results

    def send_global_decision(self, transaction_id: str, experiment_id: str, decision: int) -> None:
        logger.info(
            f"[2PC][{self.node_id}] Starting decision phase for "
            f"tx={transaction_id}, exp={experiment_id}, "
            f"decision={self._global_to_string(decision)}"
        )

        request = twopc_pb2.DecisionRequest(
            transaction_id=transaction_id,
            experiment_id=experiment_id,
            coordinator_id=self.node_id,
            decision=decision,
        )

        for participant_id, addr in PARTICIPANTS.items():
            try:
                logger.info(
                    f"Phase decision of Node {self.node_id} sends RPC SendDecision "
                    f"to Phase decision of Node {participant_id}"
                )

                channel = grpc.insecure_channel(addr)
                stub = twopc_pb2_grpc.TwoPCDecisionServiceStub(channel)
                response = stub.SendDecision(request, timeout=5)

                logger.info(
                    f"[2PC][{self.node_id}] Decision ack from {participant_id}: "
                    f"ok={response.ok}, msg={response.message}"
                )

            except grpc.RpcError as e:
                logger.error(
                    f"[2PC][{self.node_id}] Decision RPC to {participant_id} failed: "
                    f"{e.details()}"
                )

        logger.info(
            f"[2PC][{self.node_id}] Global decision "
            f"{self._global_to_string(decision)} sent for tx={transaction_id}"
        )

    @staticmethod
    def _vote_to_string(decision: int) -> str:
        if decision == twopc_pb2.VOTE_COMMIT:
            return "COMMIT"
        if decision == twopc_pb2.VOTE_ABORT:
            return "ABORT"
        return "UNKNOWN"

    @staticmethod
    def _global_to_string(decision: int) -> str:
        if decision == twopc_pb2.GLOBAL_COMMIT:
            return "GLOBAL_COMMIT"
        if decision == twopc_pb2.GLOBAL_ABORT:
            return "GLOBAL_ABORT"
        return "GLOBAL_UNKNOWN"