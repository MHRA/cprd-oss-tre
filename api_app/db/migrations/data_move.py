import datetime
import logging

from azure.cosmos.aio import CosmosClient

from db.repositories.data_move import DataMoveRepository
from models.domain.data_move_transactions import DataMoveStatus, LEGACY_DATA_MOVE_STATUS_MAP

# A DRAFT/STARTED move not updated for this long is treated as stuck and marked Failed,
# so it doesn't block its workspace once only one move at a time is allowed.
STUCK_MOVE_AGE_SECONDS = 24 * 60 * 60
STUCK_MOVE_FAILURE_REASON = "Marked as failed by migration: move did not finish"


class DataMoveMigration(DataMoveRepository):
    @classmethod
    async def create(cls, client: CosmosClient):
        cls = DataMoveMigration()
        resource_repo = await super().create(client)
        cls._container = resource_repo._container
        cls._client = resource_repo._client
        return cls

    async def update_status_values(self) -> int:
        """
        Changes DRAFT/STARTED/COMPLETED/FAILED to Processing/Completed/Failed.
        Only touches records that still hold an old value, so it is safe to run again.
        """
        now = datetime.datetime.now(datetime.timezone.utc).timestamp()
        num_updated = 0
        query = "SELECT * FROM c WHERE ARRAY_CONTAINS(@legacy_statuses, c.status)"
        parameters = [{"name": "@legacy_statuses", "value": list(LEGACY_DATA_MOVE_STATUS_MAP.keys())}]

        for transaction in await self.query(query=query, parameters=parameters):
            old_status = transaction["status"]
            new_status = LEGACY_DATA_MOVE_STATUS_MAP[old_status]

            last_updated = transaction.get("updatedWhen") or transaction.get("createdWhen") or 0
            if new_status == DataMoveStatus.Processing and now - float(last_updated) > STUCK_MOVE_AGE_SECONDS:
                new_status = DataMoveStatus.Failed
                transaction["failure_reason"] = STUCK_MOVE_FAILURE_REASON

            transaction["status"] = str(new_status)
            await self.update_item_dict(transaction)
            logging.info(f"Data move transaction {transaction['id']}: status {old_status} -> {new_status}")
            num_updated += 1

        return num_updated
