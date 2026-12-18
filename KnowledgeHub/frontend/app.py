import json
import os
from typing import Any
from urllib.parse import quote

import requests
import streamlit as st


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="KnowledgeHub | AI Claims Workspace",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)


DEFAULT_API_URL = os.getenv(
    "KNOWLEDGEHUB_API_URL",
    "http://127.0.0.1:8000",
)

REQUEST_TIMEOUT = 180

DEMO_USERS = {
    "Claims Officer": {
        "demo_id": "officer-demo",
        "user_id": "officer_001",
        "role": "claims_officer",
    },
    "Claims Reviewer": {
        "demo_id": "reviewer-demo",
        "user_id": "reviewer_001",
        "role": "claims_reviewer",
    },
}


# ============================================================
# SOFT PASTEL THEME
# ============================================================

st.markdown(
    """
    <style>

    /* Main application */

    .stApp {
        background: linear-gradient(
            135deg,
            #FAFBFF 0%,
            #F7F9FF 50%,
            #FFF9FC 100%
        );
        color: #334155;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1400px;
    }

    /* Sidebar */

    section[data-testid="stSidebar"] {
        background: linear-gradient(
            180deg,
            #EAF4FF 0%,
            #F0EDFF 55%,
            #FFF1F5 100%
        );
        border-right: 1px solid #E2E8F0;
    }

    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #475569 !important;
    }

    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label {
        color: #64748B !important;
    }

    /* Hero banner */

    .hero-banner {
        background: linear-gradient(
            120deg,
            #E0EAFF,
            #EDE9FE,
            #FCE7F3
        );
        padding: 35px;
        border-radius: 22px;
        margin-bottom: 25px;
        border: 1px solid #E9D5FF;
        box-shadow: 0 6px 20px rgba(148,163,184,0.08);
    }

    .hero-banner h1 {
        color: #475569;
        font-size: 2.5rem;
        font-weight: 750;
        margin: 0;
    }

    .hero-banner p {
        color: #64748B;
        font-size: 1.05rem;
        margin-top: 10px;
    }

    /* Feature cards */

    .feature-card {
        background: #FFFFFF;
        padding: 24px;
        border-radius: 18px;
        border: 1px solid #E8EAF2;
        box-shadow: 0 4px 15px rgba(148,163,184,0.07);
        min-height: 155px;
        margin-bottom: 20px;
    }

    .feature-card h3 {
        color: #6478A8;
        margin-bottom: 10px;
    }

    .feature-card p {
        color: #64748B;
        font-size: 0.95rem;
    }

    /* Buttons */

    div.stButton > button {
        border-radius: 12px;
        font-weight: 600;
        border: 1px solid #DDE4F0;
        transition: all 0.2s ease;
    }

    div.stButton > button[kind="primary"] {
        background: #B8C8F5;
        color: #253858;
        border: 1px solid #A5B8ED;
    }

    div.stButton > button[kind="primary"]:hover {
        background: #A9BDEF;
        color: #1E293B;
        border-color: #93A9E5;
    }

    /* Tabs */

    button[data-baseweb="tab"] {
        font-weight: 600;
        border-radius: 10px;
        color: #64748B;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: #6478A8;
        background-color: #EEF2FF;
    }

    /* Metrics */

    div[data-testid="stMetric"] {
        background: #FFFFFF;
        padding: 18px;
        border-radius: 16px;
        border: 1px solid #E6EAF5;
        box-shadow: 0 3px 12px rgba(148,163,184,0.06);
    }

    div[data-testid="stMetricValue"] {
        color: #6478A8;
        font-weight: 700;
    }

    /* Chat messages */

    div[data-testid="stChatMessage"] {
        border-radius: 16px;
        border: 1px solid #E8EAF2;
        background: #FFFFFF;
        margin-bottom: 10px;
    }

    /* Expanders */

    div[data-testid="stExpander"] {
        border-radius: 12px;
        border: 1px solid #E5E7F0;
        background: #FFFFFF;
    }

    /* Inputs */

    div[data-baseweb="input"],
    div[data-baseweb="textarea"] {
        border-radius: 10px;
    }

    /* Section headings */

    .section-heading {
        color: #6478A8;
        font-weight: 700;
        margin-bottom: 15px;
    }

    /* Footer */

    .footer {
        text-align: center;
        color: #94A3B8;
        padding: 20px;
        font-size: 0.85rem;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# SESSION STATE
# ============================================================

def initialize_state():

    defaults = {
        "session_id": None,
        "session_owner": None,
        "messages": [],
        "claim_result": None,
        "review_result": None,
        "last_review_id": None,
        "stream_events": [],
        "api_url": DEFAULT_API_URL,
        "active_user": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


initialize_state()


# ============================================================
# API HELPERS
# ============================================================

def api_request(
    method: str,
    endpoint: str,
    user: dict | None = None,
    params: dict | None = None,
    payload: dict | None = None,
    timeout: int = REQUEST_TIMEOUT,
) -> Any:

    headers = {
        "Accept": "application/json",
    }

    if user:
        headers["X-Demo-User"] = user["demo_id"]

    url = f"{st.session_state.api_url}{endpoint}"

    try:

        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=payload,
            timeout=timeout,
        )

        try:
            data = response.json()
        except ValueError:
            data = {
                "message": response.text
            }

        if not response.ok:

            detail = (
                data.get("detail", data)
                if isinstance(data, dict)
                else data
            )

            raise RuntimeError(
                f"HTTP {response.status_code}: {detail}"
            )

        return data

    except requests.exceptions.Timeout as exc:
        raise RuntimeError(
            "The API request timed out."
        ) from exc

    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(
            "Cannot connect to KnowledgeHub API. "
            "Make sure FastAPI is running."
        ) from exc


def display_result(result: Any):

    if isinstance(result, (dict, list)):
        st.json(result)
    else:
        st.write(result)


def show_error(exc: Exception):
    st.error(str(exc))


def safe_path(value: str) -> str:
    return quote(value.strip(), safe="")


# ============================================================
# SESSION MANAGEMENT
# ============================================================

def create_session(user: dict):

    result = api_request(
        method="POST",
        endpoint="/knowledge/session",
        user=user,
    )

    session_id = result.get("session_id")

    if not session_id:
        raise RuntimeError(
            "API did not return a session ID."
        )

    st.session_state.session_id = session_id
    st.session_state.session_owner = user["demo_id"]
    st.session_state.messages = []

    return session_id


def ensure_session(user: dict):

    if (
        not st.session_state.session_id
        or st.session_state.session_owner != user["demo_id"]
    ):
        return create_session(user)

    return st.session_state.session_id


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.title("🚗 KnowledgeHub")

    st.caption(
        "Northstar Assurance | AI Claims Workspace"
    )

    st.divider()

    st.subheader("⚙️ API Configuration")

    api_url = st.text_input(
        "FastAPI URL",
        value=st.session_state.api_url,
    )

    st.session_state.api_url = api_url.rstrip("/")

    st.divider()

    st.subheader("👤 Workspace Identity")

    selected_user = st.selectbox(
        "Choose your role",
        list(DEMO_USERS.keys()),
    )

    current_user = DEMO_USERS[selected_user]

    if st.session_state.active_user != current_user["demo_id"]:

        st.session_state.active_user = current_user["demo_id"]
        st.session_state.claim_result = None
        st.session_state.review_result = None
        st.session_state.stream_events = []
        st.session_state.messages = []
        st.session_state.session_id = None
        st.session_state.session_owner = None

    st.info(
        f"Current Role: {current_user['role']}"
    )

    st.divider()

    if st.button(
        "🟢 Check API Health",
        use_container_width=True,
    ):

        try:

            result = api_request(
                "GET",
                "/health",
                timeout=10,
            )

            st.success("API is online")
            display_result(result)

        except Exception as exc:
            show_error(exc)

    if st.button(
        "🔄 Create New Session",
        use_container_width=True,
    ):

        try:

            create_session(current_user)
            st.success("New session created")

        except Exception as exc:
            show_error(exc)

    if (
        st.session_state.session_owner
        == current_user["demo_id"]
        and st.session_state.session_id
    ):

        st.caption("Active Session")

        st.code(
            st.session_state.session_id
        )

    st.divider()

    st.caption(
        "✨ Intelligent claims research"
    )


# ============================================================
# WELCOME BANNER
# ============================================================

st.markdown(
    """
    <div class="hero-banner">
        <h1>🌸 Welcome to KnowledgeHub</h1>
        <p>
            Your intelligent motor insurance claims workspace.
            Explore policies, assess claims, and manage
            human-in-the-loop reviews in one place.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# DASHBOARD CARDS
# ============================================================

col1, col2, col3 = st.columns(3)

with col1:

    st.markdown(
        """
        <div class="feature-card">
            <h3>📚 Knowledge Assistant</h3>
            <p>
                Get grounded answers from insurance policies,
                SOPs, and historical claims.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col2:

    st.markdown(
        """
        <div class="feature-card">
            <h3>🚗 Smart Claims</h3>
            <p>
                Generate preliminary claim assessments
                with supporting evidence and citations.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col3:

    st.markdown(
        """
        <div class="feature-card">
            <h3>👤 Human Review</h3>
            <p>
                Review recommendations, record decisions,
                and maintain transparent audit trails.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# MAIN NAVIGATION
# ============================================================

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📚 Knowledge Assistant",
        "🚗 Claim Assessment",
        "👤 Human Review",
        "📋 Audit History",
        "📡 Live Progress",
    ]
)


# ============================================================
# TAB 1: KNOWLEDGE ASSISTANT
# ============================================================

with tab1:

    st.header("📚 Knowledge Assistant")

    st.caption(
        "Ask questions about motor insurance policies, "
        "SOPs, and historical claims."
    )

    with st.expander("🔍 Advanced Retrieval Settings"):

        top_k = st.slider(
            "Number of retrieved passages",
            min_value=1,
            max_value=20,
            value=8,
        )

        source_types = st.multiselect(
            "Document Types",
            [
                "policy",
                "sop",
                "historical_claim",
            ],
        )

        department = st.text_input(
            "Department (optional)"
        )

        version = st.text_input(
            "Document Version (optional)"
        )

        effective_date = st.text_input(
            "Effective Date (optional)",
            placeholder="YYYY-MM-DD",
        )

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

            if message.get("citations"):

                with st.expander("📎 Citations"):
                    st.json(message["citations"])

    question = st.chat_input(
        "Ask KnowledgeHub a question..."
    )

    if question:

        try:

            session_id = ensure_session(current_user)

            st.session_state.messages.append({
                "role": "user",
                "content": question,
            })

            with st.chat_message("user"):
                st.markdown(question)

            payload = {
                "question": question,
                "session_id": session_id,
                "top_k": top_k,
                "source_types": source_types or None,
                "department": department or None,
                "version": version or None,
                "effective_date": effective_date or None,
            }

            with st.spinner(
                "Searching authorized documents..."
            ):

                result = api_request(
                    method="POST",
                    endpoint="/knowledge/query",
                    user=current_user,
                    payload=payload,
                )

            answer = result.get(
                "answer",
                result.get(
                    "response",
                    "No answer returned.",
                ),
            )

            if not isinstance(answer, str):
                answer = json.dumps(
                    answer,
                    indent=2,
                    default=str,
                )

            citations = result.get(
                "citations",
                [],
            )

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "citations": citations,
            })

            with st.chat_message("assistant"):

                st.markdown(answer)

                if citations:

                    with st.expander(
                        "📎 Supporting Citations"
                    ):
                        st.json(citations)

                with st.expander(
                    "Full API Response"
                ):
                    st.json(result)

        except Exception as exc:
            show_error(exc)


# ============================================================
# TAB 2: CLAIM ASSESSMENT
# ============================================================

with tab2:

    st.header("🚗 Preliminary Claim Assessment")

    st.info(
        "AI assessments are preliminary. "
        "Final claim decisions require human review."
    )

    claim_id = st.text_input(
        "Enter Claim ID",
        value="CLM-1004",
        key="assessment_claim_id",
    )

    if st.button(
        "✨ Run Smart Assessment",
        type="primary",
    ):

        try:

            session_id = ensure_session(current_user)

            with st.spinner(
                "Running LangGraph claim workflow..."
            ):

                result = api_request(
                    method="POST",
                    endpoint=(
                        f"/claims/{safe_path(claim_id)}"
                        "/preliminary-assessment"
                    ),
                    user=current_user,
                    params={
                        "session_id": session_id,
                    },
                )

            st.session_state.claim_result = result

        except Exception as exc:
            show_error(exc)

    result = st.session_state.claim_result

    if result:

        st.subheader("📊 Assessment Overview")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(
                "Claim ID",
                str(result.get("claim_id", "N/A")),
            )

        with col2:
            st.metric(
                "Assessment Status",
                str(result.get("status", "N/A")),
            )

        with col3:
            st.metric(
                "Recommendation",
                str(result.get("recommendation", "N/A")),
            )

        st.subheader("🛡️ Policy Coverage")

        col1, col2 = st.columns(2)

        with col1:
            st.info(
                f"Policy Status: "
                f"{result.get('policy_status', 'N/A')}"
            )

        with col2:
            st.info(
                f"Coverage Result: "
                f"{result.get('coverage_result', 'N/A')}"
            )

        st.subheader("💰 Indicative Estimate")

        display_result(
            result.get("estimate", {})
        )

        st.subheader("📋 Missing Information")

        missing = result.get(
            "missing_information",
            [],
        )

        if missing:

            st.warning(
                "Additional information is required."
            )

            display_result(missing)

        else:

            st.success(
                "No missing information reported."
            )

        with st.expander("📎 Supporting Citations"):
            display_result(
                result.get("citations", [])
            )

        with st.expander("📄 Preliminary Report"):
            display_result(
                result.get("preliminary_report", {})
            )

        with st.expander("🔍 Execution Trace"):
            display_result(
                result.get("execution_trace", [])
            )

        with st.expander("⚠️ Errors"):
            display_result(
                result.get("errors", [])
            )

    st.divider()

    st.subheader("👤 Submit Claim for Human Review")

    review_claim_id = st.text_input(
        "Claim ID for Review",
        value="CLM-1004",
        key="submit_review_claim",
    )

    if st.button(
        "📤 Submit for Review",
        type="primary",
    ):

        try:

            session_id = ensure_session(current_user)

            result = api_request(
                method="POST",
                endpoint=(
                    f"/claims/{safe_path(review_claim_id)}"
                    "/submit-for-review"
                ),
                user=current_user,
                params={
                    "session_id": session_id,
                },
            )

            st.session_state.review_result = result

            if isinstance(result, dict):

                review_id = result.get(
                    "review_id"
                )

                if review_id:
                    st.session_state.last_review_id = review_id

            st.success(
                "Review request processed successfully."
            )

            display_result(result)

        except Exception as exc:
            show_error(exc)


# ============================================================
# TAB 3: HUMAN REVIEW
# ============================================================

with tab3:

    st.header("👤 Human Review Workspace")

    if current_user["role"] != "claims_reviewer":

        st.warning(
            "Switch to Claims Reviewer in the sidebar "
            "to submit review decisions."
        )

    else:

        review_id = st.text_input(
            "Review ID",
            value=st.session_state.last_review_id or "",
            key="decision_review_id",
        )

        st.subheader("📝 Review Decision")

        default_decision = {
            "decision": "request_information",
            "reason": "Additional evidence required.",
        }

        decision_text = st.text_area(
            "Decision JSON",
            value=json.dumps(
                default_decision,
                indent=2,
            ),
            height=180,
        )

        st.caption(
            "Use the fields defined by "
            "ReviewDecisionRequest in FastAPI /docs."
        )

        if st.button(
            "✅ Submit Review Decision",
            type="primary",
        ):

            try:

                if not review_id.strip():
                    raise ValueError(
                        "Review ID is required."
                    )

                decision_payload = json.loads(
                    decision_text
                )

                if not isinstance(
                    decision_payload,
                    dict,
                ):
                    raise ValueError(
                        "Decision payload must be a JSON object."
                    )

                result = api_request(
                    method="POST",
                    endpoint=(
                        f"/reviews/{safe_path(review_id)}"
                        "/decision"
                    ),
                    user=current_user,
                    payload=decision_payload,
                )

                st.success(
                    "Review decision recorded successfully."
                )

                display_result(result)

            except json.JSONDecodeError:
                st.error(
                    "Invalid JSON format."
                )

            except Exception as exc:
                show_error(exc)


# ============================================================
# TAB 4: AUDIT HISTORY
# ============================================================

with tab4:

    st.header("📋 Audit History")

    if current_user["role"] != "claims_reviewer":

        st.warning(
            "Audit history requires Claims Reviewer access."
        )

    else:

        case_id = st.text_input(
            "Enter Case ID",
            value="CLM-1004",
            key="audit_case_id",
        )

        if st.button(
            "🔍 Fetch Audit History",
            type="primary",
        ):

            try:

                result = api_request(
                    method="GET",
                    endpoint=(
                        f"/cases/{safe_path(case_id)}/audit"
                    ),
                    user=current_user,
                )

                st.subheader("Audit Records")

                display_result(result)

                st.download_button(
                    label="⬇️ Download Audit JSON",
                    data=json.dumps(
                        result,
                        indent=2,
                        default=str,
                    ),
                    file_name=(
                        f"audit_{case_id.strip()}.json"
                    ),
                    mime="application/json",
                )

            except Exception as exc:
                show_error(exc)


# ============================================================
# TAB 5: LIVE PROGRESS STREAMING
# ============================================================

with tab5:

    st.header("📡 Live Claim Progress")

    st.caption(
        "Monitor real-time workflow events "
        "from your LangGraph assessment."
    )

    stream_claim_id = st.text_input(
        "Claim ID",
        value="CLM-1004",
        key="stream_claim_id",
    )

    if st.button(
        "▶️ Start Live Assessment",
        type="primary",
    ):

        try:

            session_id = ensure_session(current_user)

            headers = {
                "Accept": "text/event-stream",
                "X-User-ID": current_user["user_id"],
                "X-User-Role": current_user["role"],
            }

            url = (
                f"{st.session_state.api_url}"
                f"/api/v1/claims/"
                f"{safe_path(stream_claim_id)}/stream"
            )

            st.session_state.stream_events = []

            progress_container = st.container()
            status_placeholder = st.empty()

            with requests.get(
                url,
                headers=headers,
                params={
                    "session_id": session_id,
                },
                stream=True,
                timeout=(10, REQUEST_TIMEOUT),
            ) as response:

                response.raise_for_status()

                event_type = None
                data_lines = []

                def process_event(
                    current_type,
                    current_lines,
                ):

                    if not current_lines:
                        return

                    payload = "\n".join(
                        current_lines
                    )

                    try:
                        event = json.loads(payload)
                    except json.JSONDecodeError:
                        return

                    if not isinstance(event, dict):
                        return

                    if current_type and not event.get("event"):
                        event["event"] = current_type

                    st.session_state.stream_events.append(
                        event
                    )

                    event_name = event.get(
                        "event",
                        "unknown",
                    )

                    message = event.get(
                        "message",
                        event_name,
                    )

                    with progress_container:

                        if event_name == "failed":
                            st.error(message)

                        elif event_name == "completed":
                            st.success(message)

                        elif event_name == "review_required":
                            st.warning(message)

                        else:
                            st.info(message)

                    status_placeholder.caption(
                        f"Latest event: {event_name}"
                    )

                for line in response.iter_lines(
                    decode_unicode=True
                ):

                    if line is None:
                        continue

                    if isinstance(line, bytes):
                        line = line.decode(
                            "utf-8",
                            errors="replace",
                        )

                    if line == "":

                        process_event(
                            event_type,
                            data_lines,
                        )

                        event_type = None
                        data_lines = []

                        continue

                    if line.startswith("event:"):
                        event_type = line[6:].strip()

                    elif line.startswith("data:"):
                        data_lines.append(
                            line[5:].lstrip()
                        )

                process_event(
                    event_type,
                    data_lines,
                )

        except requests.exceptions.RequestException as exc:
            st.error(
                f"Streaming request failed: {exc}"
            )

        except Exception as exc:
            show_error(exc)

    if st.session_state.stream_events:

        with st.expander("📊 All Progress Events"):
            st.json(
                st.session_state.stream_events
            )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.markdown(
    """
    <div class="footer">
        🚗 KnowledgeHub | Northstar Assurance<br>
        AI-Assisted Motor Claims • Human Review Required
    </div>
    """,
    unsafe_allow_html=True,
)