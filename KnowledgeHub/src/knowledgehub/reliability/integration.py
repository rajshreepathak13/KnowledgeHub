import asyncio
import inspect
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from knowledgehub.reliability.retry_policy import (
    execute_with_retry,
    with_transient_retry,
)

from knowledgehub.reliability.timeouts import (
    get_timeout,
)

from knowledgehub.reliability.gemini_fallback import (
    generate_with_fallback,
)

from knowledgehub.reliability.idempotency import (
    create_idempotent_review,
)
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from knowledgehub.reliability.retry_policy import (
    TRANSIENT_EXCEPTIONS,
    MAX_ATTEMPTS,
)



logger = logging.getLogger("knowledgehub.reliability")


def execute_with_timeout(
    operation: Callable,
    timeout_type: str,
    *args,
    **kwargs,
) -> Any:

    timeout_seconds = get_timeout(timeout_type)

    executor = ThreadPoolExecutor(max_workers=1)

    future = executor.submit(
        operation,
        *args,
        **kwargs,
    )

    try:
        return future.result(
            timeout=timeout_seconds
        )

    except TimeoutError:
        future.cancel()

        logger.warning(
            "Operation timed out: %s",
            timeout_type,
        )

        raise

    finally:
        executor.shutdown(
            wait=False,
            cancel_futures=True,
        )


def execute_reliable_operation(
    operation: Callable,
    timeout_type: str,
    *args,
    **kwargs,
) -> Any:

    def bounded_operation():

        return execute_with_timeout(
            operation,
            timeout_type,
            *args,
            **kwargs,
        )

    return execute_with_retry(
        bounded_operation
    )


async def execute_reliable_async(
    operation: Callable,
    timeout_type: str,
    *args,
    **kwargs,
) -> Any:

    timeout_seconds = get_timeout(timeout_type)

    async for attempt in AsyncRetrying(
        retry=retry_if_exception_type(
            TRANSIENT_EXCEPTIONS
        ),
        stop=stop_after_attempt(MAX_ATTEMPTS),
        wait=wait_exponential(
            multiplier=0.5,
            min=0.5,
            max=2,
        ),
        reraise=True,
    ):

        with attempt:

            if inspect.iscoroutinefunction(operation):

                return await asyncio.wait_for(
                    operation(*args, **kwargs),
                    timeout=timeout_seconds,
                )

            return await asyncio.wait_for(
                asyncio.to_thread(
                    operation,
                    *args,
                    **kwargs,
                ),
                timeout=timeout_seconds,
            )


def reliable_gemini_answer(
    question: str,
    authorized_documents: list,
) -> dict:

    return generate_with_fallback(
        question=question,
        retrieved_documents=authorized_documents,
    )


def reliable_embedding_call(
    embedding_function: Callable,
    *args,
    **kwargs,
):

    return execute_reliable_operation(
        embedding_function,
        "embeddings",
        *args,
        **kwargs,
    )


def reliable_mcp_call(
    operation: Callable,
    *args,
    **kwargs,
):

    return execute_reliable_async(
        operation,
        "mcp_tool_call",
        *args,
        **kwargs,
    )


def reliable_database_call(
    operation: Callable,
    *args,
    **kwargs,
):

    return execute_reliable_operation(
        operation,
        "database_operation",
        *args,
        **kwargs,
    )


def reliable_review_creation(
    idempotency_key: str,
    claim_id: str,
    user_id: str,
    session_id: str,
    preliminary_recommendation: str,
    rationale: str,
    evidence_references: list[dict],
) -> dict:

    return create_idempotent_review(
        idempotency_key=idempotency_key,
        claim_id=claim_id,
        user_id=user_id,
        session_id=session_id,
        preliminary_recommendation=preliminary_recommendation,
        rationale=rationale,
        evidence_references=evidence_references,
    )