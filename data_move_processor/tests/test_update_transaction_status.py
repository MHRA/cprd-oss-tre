from unittest.mock import patch

from activities.update_transaction_status import update_transaction_status


@patch("activities.update_transaction_status.update_transaction")
def test_started_completed_and_reason_are_recorded(update_transaction):
    update_transaction_status({"transaction_id": "tx-1", "workspaceId": "ws-1", "status": "Processing", "mark_started": True})
    patch_started = update_transaction.call_args.kwargs["patch"]
    assert patch_started["status"] == "Processing"
    assert "started_at" in patch_started and "completed_at" not in patch_started

    update_transaction_status({"transaction_id": "tx-1", "workspaceId": "ws-1", "status": "Failed", "mark_completed": True, "failure_reason": "why"})
    patch_final = update_transaction.call_args.kwargs["patch"]
    assert patch_final["status"] == "Failed"
    assert patch_final["failure_reason"] == "why"
    assert "completed_at" in patch_final and "started_at" not in patch_final


@patch("activities.update_transaction_status.update_transaction")
def test_missing_status_does_nothing(update_transaction):
    update_transaction_status({"transaction_id": "tx-1"})
    update_transaction.assert_not_called()
