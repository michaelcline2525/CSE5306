import time
from concurrent import futures
from typing import Callable, TypeVar

import grpc

from common import cloudber_pb2 as pb
from common import cloudber_pb2_grpc as pb_grpc
from .config import load_config

from bitgen.app.logic import generate_bits_prbs15
from encoder.app.logic import encode_frames
from faultinjector.app.logic import inject_faults
from decoder.app.logic import decode_frames
from analyzer.app.logic import analyze

T = TypeVar("T")


def _now_ms() -> float:
    return time.perf_counter() * 1000.0


def _add_stage_timing(result: pb.SimulationResult, stage: str, latency_ms: float) -> None:
    result.stage_timings.append(pb.StageTiming(stage_name=stage, latency_ms=latency_ms))


def _validate_request(req: pb.SimulationRequest) -> None:
    if not req.job_id:
        raise ValueError("job_id is required")
    if req.num_bits <= 0:
        raise ValueError("num_bits must be > 0")
    if req.frame_size <= 0:
        raise ValueError("frame_size must be > 0")
    if req.num_bits > 50_000_000:
        raise ValueError("num_bits too large for this deployment (max 50,000,000)")


class Orchestrator(pb_grpc.OrchestratorServiceServicer):
    def __init__(self):
        self.cfg = load_config()

        if self.cfg.mode == "micro":
            self._bitgen_channel = grpc.insecure_channel(self.cfg.endpoints.bitgen)
            self.bitgen = pb_grpc.BitGenServiceStub(self._bitgen_channel)

            self._encoder_channel = grpc.insecure_channel(self.cfg.endpoints.encoder)
            self.encoder = pb_grpc.EncoderServiceStub(self._encoder_channel)

            self._fault_channel = grpc.insecure_channel(self.cfg.endpoints.faultinjector)
            self.faultinjector = pb_grpc.FaultInjectorServiceStub(self._fault_channel)

            self._decoder_channel = grpc.insecure_channel(self.cfg.endpoints.decoder)
            self.decoder = pb_grpc.DecoderServiceStub(self._decoder_channel)

            self._analyzer_channel = grpc.insecure_channel(self.cfg.endpoints.analyzer)
            self.analyzer = pb_grpc.AnalyzerServiceStub(self._analyzer_channel)

    def _call_with_retries(self, fn: Callable[[], T]) -> T:
        last_exc = None
        for attempt in range(self.cfg.max_retries + 1):
            try:
                return fn()
            except grpc.RpcError as e:
                last_exc = e
                if e.code() in (grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED):
                    if attempt < self.cfg.max_retries:
                        continue
                raise
        raise last_exc  # pragma: no cover

    def RunSimulation(self, request: pb.SimulationRequest, context: grpc.ServicerContext) -> pb.SimulationResult:
        """
        Runs the full pipeline in either:
          - micro mode: orchestrator calls downstream services via gRPC
          - mono mode : orchestrator calls local logic functions (no internal gRPC)

        Requires:
          self.cfg.mode in {"micro","mono"}
          helper functions: _now_ms(), _add_stage_timing(result, stage_name, latency_ms)
          (micro) helper: self._call_with_retries(callable)
          (mono) logic fns imported:
              generate_bits_prbs15, encode_frames, inject_faults, decode_frames, analyze
        """
        start_total = _now_ms()
        final = pb.SimulationResult()
        final.status = pb.JOB_OK

        # ---- basic validation ----
        if request.num_bits <= 0 or request.frame_size <= 0:
            final.status = pb.JOB_FAILED
            final.failure_reason = "num_bits and frame_size must be > 0"
            final.total_latency_ms = _now_ms() - start_total
            return final

        # =========================================================
        # MONOLITH MODE (no internal gRPC)
        # =========================================================
        if getattr(self.cfg, "mode", "micro") == "mono":
            try:
                # 1) BitGen (local)
                t0 = _now_ms()
                tx_frames, tx_bits_total = generate_bits_prbs15(request)
                _add_stage_timing(final, "bitgen", _now_ms() - t0)

                # 2) Encode (local)
                t0 = _now_ms()
                enc_frames = encode_frames(request, tx_frames)
                _add_stage_timing(final, "encode", _now_ms() - t0)

                # 3) Fault injection (local)
                t0 = _now_ms()
                fault_frames, dropped = inject_faults(request, enc_frames)
                _add_stage_timing(final, "faultinject", _now_ms() - t0)

                # 4) Decode (local)
                t0 = _now_ms()
                rx_frames = decode_frames(request, fault_frames)
                _add_stage_timing(final, "decode", _now_ms() - t0)

                # 5) Analyze (local)
                t0 = _now_ms()
                analysis = analyze(request, tx_frames, rx_frames, dropped)
                _add_stage_timing(final, "analyze", _now_ms() - t0)

                # Fill final from analysis
                final.tx_bits_total = analysis.tx_bits_total
                final.rx_bits_total = analysis.rx_bits_total
                final.bit_errors = analysis.bit_errors
                final.ber = analysis.ber
                final.frames_total = analysis.frames_total
                final.frames_dropped = analysis.frames_dropped
                final.status = analysis.status
                final.failure_reason = analysis.failure_reason

                final.total_latency_ms = _now_ms() - start_total
                return final

            except Exception as e:
                final.status = pb.JOB_FAILED
                final.failure_reason = f"mono pipeline error: {e}"
                final.total_latency_ms = _now_ms() - start_total
                return final

        # =========================================================
        # MICROSERVICE MODE
        # =========================================================
        # 1) BitGen
        t0 = _now_ms()
        try:
            bitgen_resp = self._call_with_retries(
                lambda: self.bitgen.GenerateBits(
                    pb.BitGenRequest(sim=request),
                    timeout=self.cfg.request_timeout_s,
                )
            )
        except grpc.RpcError as e:
            final.status = pb.JOB_FAILED
            final.failure_reason = f"bitgen failed: {e.code().name} - {(e.details() or '')}".strip()
            final.total_latency_ms = _now_ms() - start_total
            return final
        _add_stage_timing(final, "bitgen", _now_ms() - t0)

        # 2) Encode
        t0 = _now_ms()
        try:
            enc_resp = self._call_with_retries(
                lambda: self.encoder.Encode(
                    pb.EncodeRequest(sim=request, frames=bitgen_resp.frames),
                    timeout=self.cfg.request_timeout_s,
                )
            )
        except grpc.RpcError as e:
            final.status = pb.JOB_FAILED
            final.failure_reason = f"encode failed: {e.code().name} - {(e.details() or '')}".strip()
            final.total_latency_ms = _now_ms() - start_total
            return final
        _add_stage_timing(final, "encode", _now_ms() - t0)

        # 3) Fault inject
        t0 = _now_ms()
        try:
            fault_resp = self._call_with_retries(
                lambda: self.faultinjector.Inject(
                    pb.FaultInjectRequest(sim=request, frames=enc_resp.frames),
                    timeout=self.cfg.request_timeout_s,
                )
            )
        except grpc.RpcError as e:
            final.status = pb.JOB_FAILED
            final.failure_reason = f"faultinject failed: {e.code().name} - {(e.details() or '')}".strip()
            final.total_latency_ms = _now_ms() - start_total
            return final
        _add_stage_timing(final, "faultinject", _now_ms() - t0)

        # 4) Decode
        t0 = _now_ms()
        try:
            dec_resp = self._call_with_retries(
                lambda: self.decoder.Decode(
                    pb.DecodeRequest(sim=request, frames=fault_resp.frames),
                    timeout=self.cfg.request_timeout_s,
                )
            )
        except grpc.RpcError as e:
            final.status = pb.JOB_FAILED
            final.failure_reason = f"decode failed: {e.code().name} - {(e.details() or '')}".strip()
            final.total_latency_ms = _now_ms() - start_total
            return final
        _add_stage_timing(final, "decode", _now_ms() - t0)

        # 5) Analyze
        t0 = _now_ms()
        try:
            analysis = self._call_with_retries(
                lambda: self.analyzer.Analyze(
                    pb.AnalyzeRequest(
                        sim=request,
                        tx_frames=bitgen_resp.frames,
                        rx_frames=dec_resp.frames,
                        frames_dropped=fault_resp.frames_dropped,
                    ),
                    timeout=self.cfg.request_timeout_s,
                )
            )
        except grpc.RpcError as e:
            final.status = pb.JOB_FAILED
            final.failure_reason = f"analyzer failed: {e.code().name} - {(e.details() or '')}".strip()
            final.total_latency_ms = _now_ms() - start_total
            return final
        _add_stage_timing(final, "analyze", _now_ms() - t0)

        # Fill final from analysis
        final.tx_bits_total = analysis.tx_bits_total
        final.rx_bits_total = analysis.rx_bits_total
        final.bit_errors = analysis.bit_errors
        final.ber = analysis.ber
        final.frames_total = analysis.frames_total
        final.frames_dropped = analysis.frames_dropped
        final.status = analysis.status
        final.failure_reason = analysis.failure_reason

        final.total_latency_ms = _now_ms() - start_total
        return final

def serve() -> None:
    cfg = load_config()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16))
    pb_grpc.add_OrchestratorServiceServicer_to_server(Orchestrator(), server)
    server.add_insecure_port(cfg.listen_addr)
    server.start()
    print(
        f"[orchestrator] listening on {cfg.listen_addr} "
        f"(mode={cfg.mode}, bitgen={cfg.endpoints.bitgen}, encoder={cfg.endpoints.encoder}, "
        f"faultinjector={cfg.endpoints.faultinjector}, decoder={cfg.endpoints.decoder}, "
        f"analyzer={cfg.endpoints.analyzer})",
        flush=True,
    )
    server.wait_for_termination()


if __name__ == "__main__":
    serve()