from datetime import datetime, timezone
import logging

from shared.cosmos_client import update_transaction


def update_transaction_status(data: dict) -> None:
    """
    Sets a transaction's status. Optional flags:
      mark_started:   also record started_at
      mark_completed: also record completed_at (the move has ended, whether Completed or Failed)
      failure_reason: why the move failed
    """
    data = data or {}
    transaction_id = data.get("transaction_id")
    workspace_id = data.get("workspaceId")
    status = data.get("status")
    logging.info(f"Updating transaction {transaction_id} in workspace {workspace_id} to status {status}")

    if not transaction_id or not status:
        logging.error(f"Cannot update transaction status: missing transaction_id or status in {data}")
        return

    now = datetime.now(timezone.utc).timestamp()
    patch = {
        "status": status,
        "updatedWhen": now,
    }
    if data.get("mark_started"):
        patch["started_at"] = now
    if data.get("mark_completed"):
        patch["completed_at"] = now
    if data.get("failure_reason"):
        patch["failure_reason"] = data["failure_reason"]

    update_transaction(
        item_id=transaction_id,
        partition_key=transaction_id,
        patch=patch,
    )
