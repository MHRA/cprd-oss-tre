# Data move transaction statuses, shared with the TRE API (api_app/models/domain/data_move_transactions.py).
STATUS_PROCESSING = "Processing"
STATUS_COMPLETED = "Completed"
STATUS_FAILED = "Failed"

# Failure reasons stored on a transaction (failure_reason) when a move ends as Failed.
REASON_NO_FILES = "There were no files to move"
REASON_LOCK_FAILED = "The study folder could not be locked for the move"
REASON_COPY_FAILED = "One or more files could not be copied"
REASON_INTEGRITY_FAILED = "The copied files did not match the originals"
REASON_UNEXPECTED_ERROR = "The move stopped because of an unexpected error"
