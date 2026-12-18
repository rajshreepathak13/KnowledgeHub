import sqlite3
from pathlib import Path
from threading import RLock

from langgraph.checkpoint.sqlite import SqliteSaver


PROJECT_ROOT = Path(__file__).resolve().parents[3]

CHECKPOINT_DIR = PROJECT_ROOT / "storage" / "checkpoints"

CHECKPOINT_PATH = CHECKPOINT_DIR / "claim_workflows.sqlite"


_connection = None
_checkpointer = None
_lock = RLock()


def get_checkpointer():

    global _connection, _checkpointer

    with _lock:

        if _checkpointer is not None:
            return _checkpointer

        CHECKPOINT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        _connection = sqlite3.connect(
            str(CHECKPOINT_PATH),
            check_same_thread=False
        )

        _checkpointer = SqliteSaver(
            _connection
        )

        _checkpointer.setup()

        return _checkpointer


def close_checkpointer():

    global _connection, _checkpointer

    with _lock:

        if _connection is not None:
            _connection.close()

        _connection = None
        _checkpointer = None


def get_workflow_config(
    user_id: str,
    session_id: str,
    claim_id: str,
    recursion_limit: int = 12
):

    if not user_id or not user_id.strip():
        raise PermissionError(
            "Trusted user identity required"
        )

    if not session_id or not session_id.strip():
        raise ValueError(
            "Session ID is required"
        )

    if not claim_id or not claim_id.strip():
        raise ValueError(
            "Claim ID is required"
        )

    if recursion_limit < 1:
        raise ValueError(
            "Recursion limit must be positive"
        )

    return {
        "configurable": {
            "thread_id": (
                f"{user_id}:{session_id}:{claim_id}"
            )
        },
        "recursion_limit": recursion_limit
    }


def get_checkpoint_state(
    graph,
    user_id: str,
    session_id: str,
    claim_id: str
):

    config = get_workflow_config(
        user_id=user_id,
        session_id=session_id,
        claim_id=claim_id
    )

    snapshot = graph.get_state(config)

    if not snapshot or not snapshot.values:
        return None

    state = dict(snapshot.values)

    if (
        state.get("user_id") != user_id
        or state.get("session_id") != session_id
        or state.get("claim_id") != claim_id
    ):
        raise PermissionError(
            "Checkpoint ownership mismatch"
        )

    return {
        "state": state,
        "next_nodes": list(snapshot.next),
        "config": snapshot.config,
        "created_at": snapshot.created_at
    }
