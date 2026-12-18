import logging

import azure.durable_functions as df

from shared.constants import (
    STATUS_PROCESSING,
    STATUS_COMPLETED,
    STATUS_FAILED,
    REASON_NO_FILES,
    REASON_LOCK_FAILED,
    REASON_COPY_FAILED,
    REASON_INTEGRITY_FAILED,
    REASON_UNEXPECTED_ERROR,
)

# Recording the final status must not be lost to a brief Cosmos error, otherwise the move
# stays 'Processing' and blocks its workspace.
STATUS_UPDATE_RETRY = df.RetryOptions(first_retry_interval_in_milliseconds=5000, max_number_of_attempts=5)


def orchestrator(context: df.DurableOrchestrationContext):
    req = context.get_input() or {}

    transaction_id = req.get("id")
    workspace_id = req.get("workspaceId")
    if not transaction_id:
        return "INVALID_INPUT"

    lease_id = None
    status = STATUS_FAILED
    failure_reason = None

    try:
        yield context.call_activity(
            "update_transaction_status",
            {
                "transaction_id": transaction_id,
                "workspaceId": workspace_id,
                "status": STATUS_PROCESSING,
                "mark_started": True,
            }
        )

        ok = yield context.call_activity("check_preconditions", req)
        if not ok:
            failure_reason = REASON_NO_FILES
        else:
            lease_id = yield context.call_activity("acquire_lock", req)
            if not lease_id:
                failure_reason = REASON_LOCK_FAILED
            else:
                files = yield context.call_activity("snapshot_files", req)

                tasks = [
                    context.call_sub_orchestrator(
                        "file_processor_orchestrator",
                        {
                            "transaction_id": transaction_id,
                            "file": f,
                            "req": req
                        }
                    )
                    for f in files
                ]
                results = yield context.task_all(tasks)

                if not all(results):
                    failure_reason = REASON_COPY_FAILED
                else:
                    intact = yield context.call_activity(
                        "check_integrity",
                        {"transaction_id": transaction_id, "req": req}
                    )
                    if not intact:
                        failure_reason = REASON_INTEGRITY_FAILED
                    else:
                        delete_tasks = [
                            context.call_activity(
                                "delete_source_files",
                                {"file": f, "req": req}
                            )
                            for f in files
                        ]
                        yield context.task_all(delete_tasks)

                        # F7: recalculate Explore and Analyse storage here, before the final status is written.
                        status = STATUS_COMPLETED

    except Exception as e:
        if not context.is_replaying:
            logging.exception(f"Data move {transaction_id} failed with an unexpected error: {e}")
        status = STATUS_FAILED
        failure_reason = REASON_UNEXPECTED_ERROR

    try:
        final_update = {
            "transaction_id": transaction_id,
            "workspaceId": workspace_id,
            "status": status,
            "mark_completed": True,
        }
        if failure_reason:
            final_update["failure_reason"] = failure_reason
        yield context.call_activity_with_retry("update_transaction_status", STATUS_UPDATE_RETRY, final_update)
    finally:
        if lease_id:
            yield context.call_activity(
                "release_lock",
                {"req": req, "lease_id": lease_id}
            )

    try:
        yield context.call_activity(
            "send_status_event",
            {"status": status, "transaction": transaction_id, "req": req}
        )
    except Exception as e:
        # The move has finished and its status is recorded; a failed email must not change that.
        if not context.is_replaying:
            logging.warning(f"Could not send status email for data move {transaction_id}: {e}")

    return status


# Export for v2 SDK - decorator-based approach
main = orchestrator
