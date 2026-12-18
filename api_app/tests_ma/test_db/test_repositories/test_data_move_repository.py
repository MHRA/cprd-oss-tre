from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from mock import patch

from db.repositories.data_move import DataMoveRepository
from models.domain.authentication import User
from models.domain.data_move_transactions import DataMoveStatus

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def data_move_repo():
    with patch('db.repositories.base.BaseRepository._get_container', return_value=AsyncMock()):
        with patch('azure.cosmos.CosmosClient') as cosmos_client_mock:
            yield await DataMoveRepository.create(cosmos_client_mock)


async def test_new_transaction_is_created_as_processing(data_move_repo):
    user = User(id="user-1", name="Test User", email="test@example.com", roles=[])

    transaction = data_move_repo.create_datamove_request_item("26-12349e", "ws-1", user)

    assert transaction.status == DataMoveStatus.Processing


async def test_in_progress_check_includes_processing_and_legacy_statuses(data_move_repo):
    data_move_repo.query = AsyncMock(return_value=[])

    await data_move_repo.get_datamove_in_progress_transactions("ws-1", "26-12349e")

    parameters = {p["name"]: p["value"] for p in data_move_repo.query.await_args.kwargs["parameters"]}
    assert set(parameters["@statuses"]) == {"Processing", "DRAFT", "STARTED"}
    assert "Completed" not in parameters["@statuses"]
