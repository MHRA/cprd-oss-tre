from typing import List
import uuid
import datetime

from pydantic import parse_obj_as
from azure.cosmos.aio import CosmosClient

from models.domain.data_move_transactions import DataMoveTransactions, DataMoveStatus
from models.schemas.data_move_transactions import DataMoveTransactionRequest
from models.domain.authentication import User
from db.repositories.base import BaseRepository
from core import config


# DRAFT/STARTED are written by data move processor versions before 0.0.59. Keep them here so a move
# run by an older processor still counts as in progress while the API and processor are rolled out.
IN_PROGRESS_STATUSES = [str(DataMoveStatus.Processing), "DRAFT", "STARTED"]


class DataMoveRepository(BaseRepository):

    @classmethod
    async def create(cls, client: CosmosClient):
        cls = DataMoveRepository()
        await super().create(client, config.STATE_STORE_DATA_MOVE_TRANSACTIONS)
        return cls

    @staticmethod
    def datamove_requests_query():
        return "SELECT * FROM c"

    async def get_datamove_requests(self, workspace_id: str) -> List[DataMoveTransactions]:
        query = "SELECT * FROM c WHERE c.workspaceId = @workspace_id"
        parameters = [
            {"name": "@workspace_id", "value": workspace_id}
        ]

        datamove_requests = await self.query(
            query=query,
            parameters=parameters
        )

        return parse_obj_as(List[DataMoveTransactions], datamove_requests)

    async def get_amsl_datamove_requests(self, workspace_id: str) -> List[DataMoveTransactions]:
        query = "SELECT * FROM c WHERE c.amsl_workspace_id = @amsl_workspace_id"
        parameters = [
            {"name": "@amsl_workspace_id", "value": workspace_id}
        ]

        datamove_requests = await self.query(
            query=query,
            parameters=parameters
        )

        return parse_obj_as(List[DataMoveTransactions], datamove_requests)

    async def get_datamove_in_progress_transactions(self, workspace_id: str, protocol_id: str) -> List[DataMoveTransactions]:
        query = "SELECT * FROM c WHERE c.workspaceId = @workspace_id AND c.protocol_id = @protocol_id AND ARRAY_CONTAINS(@statuses, c.status)"
        parameters = [
            {"name": "@workspace_id", "value": workspace_id},
            {"name": "@protocol_id", "value": protocol_id},
            {"name": "@statuses", "value": IN_PROGRESS_STATUSES}
        ]

        datamove_requests = await self.query(
            query=query,
            parameters=parameters
        )

        return parse_obj_as(List[DataMoveTransactions], datamove_requests)

    def create_datamove_request_item(
        self,
        emsl_protocol_id: str,
        workspace_id: str,
        user: User
    ) -> DataMoveTransactions:

        full_datamove_request_id = str(uuid.uuid4())
        now = datetime.datetime.utcnow().timestamp()

        datamove_request = DataMoveTransactions(
            id=full_datamove_request_id,
            workspaceId=workspace_id,
            protocol_id=emsl_protocol_id,
            amsl_workspace_id="",
            amsl_protocol_id="",
            files_size=0.0,
            files=[],
            date_time=now,
            status=DataMoveStatus.Processing,
            createdBy=user,
            createdWhen=now,
            updatedBy=user,
            updatedWhen=now,
        )

        return datamove_request
