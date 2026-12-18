import logging
import time
from uuid import uuid4


logging.basicConfig(level=logging.INFO)

logger = logging.getLogger("knowledgehub")


class ExecutionTracker:

    def __init__(self):
        self.trace_id = str(uuid4())
        self.start_time = time.perf_counter()

    def on_start(self, operation: str):

        logger.info(
            "Trace=%s Operation=%s Status=STARTED",
            self.trace_id,
            operation
        )

    def on_success(self, operation: str):

        duration = time.perf_counter() - self.start_time

        logger.info(
            "Trace=%s Operation=%s Status=SUCCESS Duration=%.3fs",
            self.trace_id,
            operation,
            duration
        )

    def on_error(self, operation: str, error: Exception):

        logger.error(
            "Trace=%s Operation=%s Status=FAILED ErrorType=%s",
            self.trace_id,
            operation,
            type(error).__name__
        )