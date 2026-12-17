from opentelemetry import trace
from opentelemetry.trace import Tracer

from app.settings import settings

TRACE_PROJECT = "assistant"


def get_tracer() -> Tracer:
    if not settings.OPENTELEMETRY_TRACES_ENABLED:
        return trace.get_tracer("app.assistant")
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": settings.OPENTELEMETRY_TRACES_SERVICE_NAME,
                "openinference.project.name": TRACE_PROJECT,
            }
        )
    )
    provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(
                endpoint=settings.OPENTELEMETRY_TRACES_ENDPOINT,
                insecure=settings.OPENTELEMETRY_TRACES_ENDPOINT_INSECURE,
            ),
            max_queue_size=256,
            max_export_batch_size=64,
        )
    )
    return provider.get_tracer("app.assistant")
