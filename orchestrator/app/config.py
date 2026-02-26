import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceEndpoints:
    bitgen: str
    encoder: str
    faultinjector: str
    decoder: str
    analyzer: str


@dataclass(frozen=True)
class OrchestratorConfig:
    mode: str  # "micro" or "mono"
    listen_addr: str
    request_timeout_s: float
    max_retries: int
    endpoints: ServiceEndpoints


def load_config() -> OrchestratorConfig:
    endpoints = ServiceEndpoints(
        bitgen=os.getenv("BITGEN_ADDR", "localhost:50051"),
        encoder=os.getenv("ENCODER_ADDR", "localhost:50052"),
        faultinjector=os.getenv("FAULTINJECTOR_ADDR", "localhost:50053"),
        decoder=os.getenv("DECODER_ADDR", "localhost:50054"),
        analyzer=os.getenv("ANALYZER_ADDR", "localhost:50055"),
    )

    mode = os.getenv("ORCH_MODE", "micro").strip().lower()
    if mode not in ("micro", "mono"):
        mode = "micro"

    return OrchestratorConfig(
        mode=mode,
        listen_addr=os.getenv("ORCH_LISTEN_ADDR", "0.0.0.0:50050"),
        request_timeout_s=float(os.getenv("ORCH_TIMEOUT_S", "5.0")),
        max_retries=int(os.getenv("ORCH_MAX_RETRIES", "1")),
        endpoints=endpoints,
    )