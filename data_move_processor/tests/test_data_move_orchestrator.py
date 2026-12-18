import pytest

from orchestrators.data_move_orchestrator import orchestrator
from shared.constants import (
    STATUS_PROCESSING, STATUS_COMPLETED, STATUS_FAILED,
    REASON_NO_FILES, REASON_LOCK_FAILED, REASON_COPY_FAILED, REASON_INTEGRITY_FAILED, REASON_UNEXPECTED_ERROR,
)

REQUEST = {"id": "tx-1", "workspaceId": "ws-1", "protocol_id": "26-12349e", "files": [{"file_name": "a.csv"}]}


class Task:
    def __init__(self, name, data, with_retry=False):
        self.name = name
        self.data = data
        self.with_retry = with_retry


class FakeContext:
    """Records the activities the orchestrator calls and answers them from `handlers`."""

    is_replaying = False

    def __init__(self, request):
        self._request = request
        self.calls = []

    def get_input(self):
        return self._request

    def call_activity(self, name, data):
        return Task(name, data)

    def call_activity_with_retry(self, name, retry_options, data):
        return Task(name, data, with_retry=True)

    def call_sub_orchestrator(self, name, data):
        return Task(name, data)

    def task_all(self, tasks):
        return Task("task_all", tasks)


def default_handlers():
    return {
        "update_transaction_status": None,
        "check_preconditions": True,
        "acquire_lock": "lease-1",
        "snapshot_files": ["a.csv", "b.csv"],
        "file_processor_orchestrator": True,
        "check_integrity": True,
        "delete_source_files": None,
        "release_lock": None,
        "send_status_event": None,
    }


def run(handlers=None, request=REQUEST):
    """Drives the orchestrator generator to the end. Returns (result, context)."""
    answers = default_handlers()
    answers.update(handlers or {})
    context = FakeContext(request)

    def resolve(task):
        context.calls.append(task)
        answer = answers[task.name]
        if isinstance(answer, Exception):
            raise answer
        return answer

    generator = orchestrator(context)
    try:
        task = next(generator)
        while True:
            try:
                result = [resolve(t) for t in task.data] if task.name == "task_all" else resolve(task)
            except Exception as e:
                task = generator.throw(e)
                continue
            task = generator.send(result)
    except StopIteration as stop:
        return stop.value, context


def status_updates(context):
    return [c for c in context.calls if c.name == "update_transaction_status"]


def final_update(context):
    return status_updates(context)[-1]


def called(context, name):
    return [c for c in context.calls if c.name == name]


def test_successful_move_is_completed_with_timestamps():
    result, context = run()

    assert result == STATUS_COMPLETED
    first = status_updates(context)[0].data
    assert first["status"] == STATUS_PROCESSING and first["mark_started"]
    last = final_update(context)
    assert last.data["status"] == STATUS_COMPLETED
    assert last.data["mark_completed"]
    assert "failure_reason" not in last.data
    assert last.with_retry
    assert len(called(context, "delete_source_files")) == 2
    assert len(called(context, "release_lock")) == 1
    assert called(context, "send_status_event")[0].data["status"] == STATUS_COMPLETED


@pytest.mark.parametrize("handlers, reason, lock_released", [
    ({"check_preconditions": False}, REASON_NO_FILES, False),
    ({"acquire_lock": None}, REASON_LOCK_FAILED, False),
    ({"file_processor_orchestrator": False}, REASON_COPY_FAILED, True),
    ({"check_integrity": False}, REASON_INTEGRITY_FAILED, True),
    ({"snapshot_files": RuntimeError("storage down")}, REASON_UNEXPECTED_ERROR, True),
    ({"check_preconditions": RuntimeError("boom")}, REASON_UNEXPECTED_ERROR, False),
])
def test_every_failure_records_failed_with_a_reason(handlers, reason, lock_released):
    result, context = run(handlers)

    assert result == STATUS_FAILED
    last = final_update(context)
    assert last.data["status"] == STATUS_FAILED
    assert last.data["failure_reason"] == reason
    assert last.data["mark_completed"]
    assert bool(called(context, "release_lock")) == lock_released
    assert not called(context, "delete_source_files")
    assert called(context, "send_status_event")[0].data["status"] == STATUS_FAILED


def test_failed_email_does_not_change_the_result():
    result, context = run({"send_status_event": RuntimeError("notify down")})

    assert result == STATUS_COMPLETED
    assert final_update(context).data["status"] == STATUS_COMPLETED


def test_lock_is_released_even_if_final_status_update_fails():
    answers = default_handlers()
    context = FakeContext(REQUEST)
    generator = orchestrator(context)
    task = next(generator)
    status_update_count = 0
    with pytest.raises(RuntimeError):
        while True:
            context.calls.append(task)
            if task.name == "update_transaction_status":
                status_update_count += 1
                if status_update_count == 2:
                    task = generator.throw(RuntimeError("cosmos down"))
                    continue
            result = [answers[t.name] for t in task.data] if task.name == "task_all" else answers[task.name]
            task = generator.send(result)
    assert called(context, "release_lock")


def test_request_without_id_is_rejected():
    result, context = run(request={"workspaceId": "ws-1"})

    assert result == "INVALID_INPUT"
    assert not context.calls
