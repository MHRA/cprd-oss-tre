from enum import StrEnum
from pydantic import Field, validator
from typing import List, Optional
from models.domain.azuretremodel import AzureTREModel


class DataMoveStatus(StrEnum):
    """
    Status of a data move transaction
    """
    Processing = "Processing"
    Completed = "Completed"
    Failed = "Failed"


# Values stored before the status model changed (removed by DataMoveMigration).
LEGACY_DATA_MOVE_STATUS_MAP = {
    "DRAFT": DataMoveStatus.Processing,
    "STARTED": DataMoveStatus.Processing,
    "COMPLETED": DataMoveStatus.Completed,
    "FAILED": DataMoveStatus.Failed,
}


class DataMoveFile(AzureTREModel):
    file_name: str = Field(title="File Name", description="Name of the file being moved")
    file_size: float = Field(title="File Size", description="Size of the file being moved in bytes")


class DataMoveTransactions(AzureTREModel):
    """
    DataMoveTransactions model
    """
    id: str = Field(title="Id", description="GUID identifying the resource")
    workspaceId: str = Field(title="Workspace Id", description="GUID identifying the workspace")
    protocol_id: str = Field(title="Protocol Id", description=" the protocol")
    amsl_workspace_id: str = Field(title="AMSL Workspace Id", description="GUID identifying the destination workspace for the data move")
    amsl_protocol_id: str = Field(title="AMSL Protocol Id", description="GUID identifying the destination protocol for the data move")
    files_size: float = Field(title="Total Files Size", description="Size of the file being moved in bytes")
    # files: list = Field(title="Files", description="List of files being moved with their details")
    files: List[DataMoveFile] = Field(title="Files", description="List of files being moved with their details", default = [])
    date_time: float = Field(title="Date Time", description="POSIX Timestamp for when the data move transaction occurred")
    status: DataMoveStatus = Field(title="Status", description="Status of the data move transaction")
    failure_reason: Optional[str] = Field(None, title="Failure Reason", description="Why the data move failed, when its status is Failed")
    started_at: Optional[float] = Field(None, title="Started At", description="POSIX Timestamp for when the processor started the data move")
    completed_at: Optional[float] = Field(None, title="Completed At", description="POSIX Timestamp for when the data move ended, whether it completed or failed")
    createdBy: dict = {}
    createdWhen: float = Field("", title="POSIX Timestamp for when the operation was submitted")
    updatedBy:dict = {}
    updatedWhen: float = Field("", title="POSIX Timestamp for When the operation was updated")

    @validator("status", pre=True)
    def map_legacy_status(cls, value):
        # Records not yet migrated, or written by an older processor during a rollout, still parse.
        return LEGACY_DATA_MOVE_STATUS_MAP.get(value, value)
