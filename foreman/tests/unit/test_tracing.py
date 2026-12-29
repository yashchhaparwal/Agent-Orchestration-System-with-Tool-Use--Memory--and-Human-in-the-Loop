import pytest
from langgraph.errors import GraphInterrupt
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from packages.orchestrator.tracing.otel import span


def test_interrupt_is_not_marked_as_error(spans: InMemorySpanExporter) -> None:
    with pytest.raises(GraphInterrupt), span("node.outer"), span("hitl.interrupt"):
        raise GraphInterrupt()

    finished = spans.get_finished_spans()
    assert [s.name for s in finished] == ["hitl.interrupt", "node.outer"]
    for s in finished:
        assert s.status.status_code == StatusCode.UNSET
        assert s.attributes["interrupted"] is True
        assert not s.events


def test_real_exception_is_still_marked_as_error(spans: InMemorySpanExporter) -> None:
    with pytest.raises(ValueError), span("node.plan"):
        raise ValueError("boom")

    (finished,) = spans.get_finished_spans()
    assert finished.status.status_code == StatusCode.ERROR
    assert finished.status.description == "ValueError: boom"
    assert [e.name for e in finished.events] == ["exception"]
