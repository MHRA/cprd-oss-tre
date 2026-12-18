import os
import sys
import types

# Make the function app's packages (orchestrators, activities, shared) importable.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# The orchestrator only needs RetryOptions and the context type from the Durable Functions SDK.
# Stub them when the SDK isn't installed, so the orchestration logic can be tested anywhere.
try:
    import azure.durable_functions  # noqa: F401
except ImportError:
    stub = types.ModuleType("azure.durable_functions")

    class RetryOptions:
        def __init__(self, first_retry_interval_in_milliseconds, max_number_of_attempts):
            self.first_retry_interval_in_milliseconds = first_retry_interval_in_milliseconds
            self.max_number_of_attempts = max_number_of_attempts

    stub.RetryOptions = RetryOptions
    stub.DurableOrchestrationContext = object
    sys.modules["azure.durable_functions"] = stub
