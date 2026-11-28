from .models import AgentExecutionEvent


def record_execution_event(execution, event_type, message="", *, actor=None, details=None):
    """Append a safe, metadata-only event to an execution's audit timeline."""
    return AgentExecutionEvent.objects.create(
        execution=execution,
        event_type=event_type,
        message=message,
        actor=actor,
        details=details or {},
    )
