import asyncio
import json
from uuid import uuid4

from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from knowledgehub.adk_poc.agent import root_agent


load_dotenv()


APP_NAME = "knowledgehub_adk_poc"


async def run_adk_claim_research(
    claim_id: str,
    user_id: str = "demo_claims_officer",
) -> dict:

    if not isinstance(claim_id, str) or not claim_id.strip():
        raise ValueError("claim_id is required")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id is required")

    claim_id = claim_id.strip()
    user_id = user_id.strip()

    session_id = str(uuid4())

    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=(
                    f"Research motor insurance claim {claim_id}. "
                    "Retrieve the claim details, check policy "
                    "coverage, and summarize the preliminary "
                    "findings. Do not approve or reject the claim."
                )
            )
        ],
    )

    final_answer = ""
    tool_calls = []
    tool_responses = []

    try:

        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=message,
        ):

            content = event.content

            if content is not None:

                for part in content.parts or []:

                    if part.function_call is not None:

                        tool_calls.append({
                            "name": part.function_call.name,
                            "arguments": dict(
                                part.function_call.args or {}
                            ),
                        })

                    if part.function_response is not None:

                        tool_responses.append({
                            "name": part.function_response.name,
                            "response": (
                                part.function_response.response
                            ),
                        })

            if event.is_final_response():

                if content is not None:

                    final_answer = "\n".join(
                        part.text
                        for part in content.parts or []
                        if part.text
                    ).strip()

        return {
            "claim_id": claim_id,
            "session_id": session_id,
            "framework": "google_adk",
            "status": (
                "completed"
                if final_answer
                else "incomplete"
            ),
            "answer": final_answer,
            "tool_calls": tool_calls,
            "tool_responses": tool_responses,
            "tool_call_count": len(tool_calls),
            "human_review_required": True,
        }

    except Exception as exc:

        return {
            "claim_id": claim_id,
            "session_id": session_id,
            "framework": "google_adk",
            "status": "error",
            "answer": "",
            "tool_calls": tool_calls,
            "tool_responses": tool_responses,
            "tool_call_count": len(tool_calls),
            "human_review_required": True,
            "error_code": "ADK_EXECUTION_ERROR",
            "error_type": type(exc).__name__,
        }


async def main():

    result = await run_adk_claim_research(
        claim_id="CLM-1004",
    )

    print(
        json.dumps(
            result,
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())