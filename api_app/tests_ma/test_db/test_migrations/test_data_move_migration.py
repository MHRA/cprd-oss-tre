import time
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from mock import patch

from db.migrations.data_move import DataMoveMigration, STUCK_MOVE_AGE_SECONDS
from models.domain.data_move_transactions import DataMoveTransactions, DataMoveStatus

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def data_move_migrator():
    with patch('db.repositories.base.BaseRepository._get_container', return_value=AsyncMock()):
        with patch('azure.cosmos.CosmosClient') as cosmos_client_mock:
            migrator = await DataMoveMigration.create(cosmos_client_mock)
            migrator.update_item_dict = AsyncMock()
            yield migrator


def transaction(transaction_id: str, status: str, updated_when: float) -> dict:
    return {
        "id": transaction_id,
        "workspaceId": "ws-1",
        "protocol_id": "26-12349e",
        "amsl_workspace_id": "",
        "amsl_protocol_id": "",
        "files_size": 0.0,
        "files": [],
        "date_time": updated_when,
        "status": status,
        "createdWhen": updated_when,
        "updatedWhen": updated_when,
    }


async def test_maps_old_statuses_to_new_values(data_move_migrator):
    now = time.time()
    stale = now - STUCK_MOVE_AGE_SECONDS - 60
    data_move_migrator.query = AsyncMock(return_value=[
        transaction("completed", "COMPLETED", stale),
        transaction("failed", "FAILED", stale),
        transaction("recent-draft", "DRAFT", now),
        transaction("recent-started", "STARTED", now),
        transaction("stuck-draft", "DRAFT", stale),
        transaction("stuck-started", "STARTED", stale),
    ])

    num_updated = await data_move_migrator.update_status_values()

    assert num_updated == 6
    saved = {call.args[0]["id"]: call.args[0] for call in data_move_migrator.update_item_dict.await_args_list}
    assert saved["completed"]["status"] == "Completed"
    assert saved["failed"]["status"] == "Failed"
    assert saved["recent-draft"]["status"] == "Processing"
    assert saved["recent-started"]["status"] == "Processing"
    assert saved["stuck-draft"]["status"] == "Failed"
    assert saved["stuck-started"]["status"] == "Failed"
    assert "failure_reason" in saved["stuck-started"]
    assert "failure_reason" not in saved["recent-started"]


async def test_only_queries_records_with_old_values(data_move_migrator):
    data_move_migrator.query = AsyncMock(return_value=[])

    assert await data_move_migrator.update_status_values() == 0

    parameters = data_move_migrator.query.await_args.kwargs["parameters"]
    assert set(parameters[0]["value"]) == {"DRAFT", "STARTED", "COMPLETED", "FAILED"}
    data_move_migrator.update_item_dict.assert_not_called()


@pytest.mark.parametrize("stored, expected", [
    ("DRAFT", DataMoveStatus.Processing),
    ("STARTED", DataMoveStatus.Processing),
    ("COMPLETED", DataMoveStatus.Completed),
    ("FAILED", DataMoveStatus.Failed),
    ("Processing", DataMoveStatus.Processing),
    ("Completed", DataMoveStatus.Completed),
])
async def test_model_reads_old_and_new_status_values(stored, expected):
    assert DataMoveTransactions(**transaction("t", stored, time.time())).status == expected
