import time
from functools import wraps
from typing import Callable, TypeVar

from google.api_core.exceptions import (
    DeadlineExceeded,
    ResourceExhausted,
    ServiceUnavailable,
    InternalServerError,
)

from httpx import (
    TimeoutException,
    ConnectError,
)

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

import logging


logger = logging.getLogger("knowledgehub.reliability")


TRANSIENT_EXCEPTIONS = (
    TimeoutError,
    ConnectionError,
    TimeoutException,
    ConnectError,
    DeadlineExceeded,
    ResourceExhausted,
    ServiceUnavailable,
    InternalServerError,
)


MAX_RETRIES = 2
MAX_ATTEMPTS = MAX_RETRIES + 1


def with_transient_retry(func: Callable):

    @wraps(func)
    @retry(
        retry=retry_if_exception_type(
            TRANSIENT_EXCEPTIONS
        ),
        stop=stop_after_attempt(MAX_ATTEMPTS),
        wait=wait_exponential(
            multiplier=0.5,
            min=0.5,
            max=2,
        ),
        before_sleep=before_sleep_log(
            logger,
            logging.WARNING,
        ),
        reraise=True,
    )
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)

    return wrapper


def execute_with_retry(
    operation: Callable,
    *args,
    **kwargs,
):
    @with_transient_retry
    def execute():
        return operation(*args, **kwargs)

    return execute()