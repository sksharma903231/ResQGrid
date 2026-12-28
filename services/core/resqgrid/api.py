"""Local-only FastAPI adapter. Never deploy publicly without security review."""
from dataclasses import asdict
from threading import Lock
from uuid import uuid4
from fastapi import Request, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field
from .domain import Observation, DomainError
from .simulation import load_fixture, observations, public_config
from .application import Session
from .traffic_demo import traffic_demo
from .metro import frame as metro_frame, query as metro_query
from .command_centre import frame as command_frame, setup as command_setup
from .progression import load_scenarios, public_catalog, generate_run

app = FastAPI(title="ResQGrid SIMULATION ONLY", version="0.2.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
sessions: dict[str, Session] = {}
sessions_lock = Lock()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Seed(Strict):
    seed: int = Field(ge=0, le=2**31 - 1)


class ScenarioRequest(Seed):
    scenario_id: str = Field(min_length=1, max_length=80)
    replace_session_id: str | None = Field(default=None, min_length=1, max_length=80)


class Event(Strict):
    event_id: str = Field(min_length=1, max_length=80)
    incident_id: str = Field(min_length=1, max_length=80)
    source_id: str = Field(min_length=1, max_length=80)
    source_kind: str = Field(min_length=1, max_length=32)
    field: str = Field(min_length=1, max_length=32)
    value: str | int | bool
    occurred_s: int
    received_s: int


class Recommendation(Strict):
    expected_revision: int = Field(ge=0)


class Confirmation(Recommendation):
    recommendation_id: str = Field(min_length=1, max_length=80)
    confirmation_key: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=200)


@app.exception_handler(DomainError)
async def domain_error(_, exc: DomainError):
    return JSONResponse(status_code={"INVALID": 422, "CONFLICT": 409, "NOT_FOUND": 404, "LIMIT": 429}.get(exc.code, 400), content={"code": exc.code, "message": str(exc), "simulation": True})


def find(session_id: str) -> Session:
    with sessions_lock:
        session = sessions.get(session_id)
    if session is None:
        raise HTTPException(404, "Unknown simulation session")
    return session


@app.post("/api/sessions", status_code=201)
def create_session():
    with sessions_lock:
        if len(sessions) >= 16:
            raise HTTPException(429, "Local session limit; restart the local process")
        session_id = uuid4().hex
        sessions[session_id] = Session(**public_config(load_fixture()))
    return {"session_id": session_id, "simulation": True}


@app.get("/api/scenarios")
def scenarios():
    return {"simulation": True, "scenarios": public_catalog(load_scenarios())}


@app.post("/api/scenario-sessions", status_code=201)
def create_scenario_session(request: ScenarioRequest):
    run = generate_run(load_scenarios(), request.scenario_id, request.seed)
    session = Session(**public_config(load_fixture()), run=run)
    with sessions_lock:
        old = request.replace_session_id
        if old is not None and old not in sessions:
            raise HTTPException(404, "Unknown simulation session")
        if old is None and len(sessions) >= 16:
            raise HTTPException(429, "Local session limit; restart the local process")
        session_id = uuid4().hex
        if old is not None:
            del sessions[old]
        sessions[session_id] = session
    return {"session_id": session_id, "simulation": True, "snapshot": session.snapshot(run.incident_id)}


@app.post("/api/sessions/{session_id}/step")
def step(session_id: str, request: Recommendation):
    return find(session_id).advance(request.expected_revision)


@app.post("/api/sessions/{session_id}/reset", status_code=201)
def reset_session(session_id: str):
    # Replace the isolated world, not the global process. An old URL can
    # never address the new world or carry over its reservations.
    with sessions_lock:
        if session_id not in sessions:
            raise HTTPException(404, "Unknown simulation session")
        replacement = Session(**public_config(load_fixture()))
        new_id = uuid4().hex
        del sessions[session_id]
        sessions[new_id] = replacement
    return {"session_id": new_id, "simulation": True}


@app.post("/api/sessions/{session_id}/generate")
def generate(session_id: str, request: Seed):
    if find(session_id).run is not None:
        raise DomainError("INVALID", "Progression sessions use the step endpoint")
    return {"events": [asdict(e) for e in observations(load_fixture(), request.seed)], "simulation": True}


@app.post("/api/sessions/{session_id}/incidents")
def ingest(session_id: str, request: Event):
    return find(session_id).ingest(Observation(**request.model_dump()))


@app.get("/api/sessions/{session_id}/incidents/{incident_id}")
def get_incident(session_id: str, incident_id: str):
    return find(session_id).snapshot(incident_id)


@app.post("/api/sessions/{session_id}/incidents/{incident_id}/recommend")
def recommendation(session_id: str, incident_id: str, request: Recommendation):
    result = find(session_id).recommendation(incident_id, request.expected_revision)
    # The domain recommendation is deterministic; the API token also binds it
    # to its isolated run so a reset cannot accidentally revive an old proposal.
    return {**result, "recommendation_id": f"{session_id}-{result['recommendation_id']}"}


@app.post("/api/sessions/{session_id}/incidents/{incident_id}/confirm")
def confirmation(session_id: str, incident_id: str, request: Confirmation):
    session = find(session_id)
    prefix = f"{session_id}-"
    if not request.recommendation_id.startswith(prefix):
        raise DomainError("CONFLICT", "Recommendation belongs to another simulation run")
    return session.confirm(incident_id, request.recommendation_id[len(prefix):], request.expected_revision, request.confirmation_key, request.reason)

# Joint worlds use the same local-only safety boundary and separate bounded registry.
from .joint_session import JointSession, create_joint, POLICY

joint_sessions: dict[str, JointSession] = {}


class JointSeed(Seed):
    replace_session_id: str | None = Field(default=None, min_length=1, max_length=80)


class JointConfirmation(Confirmation):
    strategy: str = Field(pattern="^[ABCD]$")
    allow_partial: bool = False


def find_joint(session_id: str) -> JointSession:
    with sessions_lock:
        result = joint_sessions.get(session_id)
    if result is None:
        raise HTTPException(404, "Unknown joint simulation session")
    return result


@app.post("/api/joint-sessions", status_code=201)
def new_joint(request: JointSeed):
    session = create_joint(request.seed)
    with sessions_lock:
        old = request.replace_session_id
        if old is not None and old not in joint_sessions:
            raise HTTPException(404, "Unknown joint simulation session")
        if old is None and len(joint_sessions) >= 16:
            raise HTTPException(429, "Local joint session limit")
        sid = uuid4().hex
        if old is not None:
            del joint_sessions[old]
        joint_sessions[sid] = session
    return {"session_id": sid, "snapshot": session.snapshot(), "simulation": True}


@app.get("/api/joint-sessions/{sid}")
def joint_snapshot(sid: str):
    return find_joint(sid).snapshot()


@app.post("/api/joint-sessions/{sid}/step")
def joint_step(sid: str, request: Recommendation):
    return find_joint(sid).advance(request.expected_revision)


@app.post("/api/joint-sessions/{sid}/compare")
def joint_compare(sid: str, request: Recommendation):
    result = find_joint(sid).recommend(request.expected_revision)
    return {**result, "recommendation_id": f"{sid}-{result['recommendation_id']}"}


@app.post("/api/joint-sessions/{sid}/confirm")
def joint_confirm(sid: str, request: JointConfirmation):
    session = find_joint(sid)
    prefix = f"{sid}-"
    if not request.recommendation_id.startswith(prefix):
        raise DomainError("CONFLICT", "Recommendation belongs to another simulation run")
    return session.confirm(request.expected_revision, request.recommendation_id[len(prefix):],
                           request.strategy, request.confirmation_key, request.reason, request.allow_partial)

# Stage 3B: additive isolated coverage laboratory.
from .coverage_api import router as coverage_router
app.include_router(coverage_router)

@app.get("/api/traffic/replay")
def traffic_replay():
    return traffic_demo()

@app.get("/api/simulator")
def simulator_setup():
    return command_setup()


@app.post("/api/simulator")
def simulator_frame(payload: dict):
    return command_frame(payload)

@app.get("/api/metro")
def metro_catalog(request: Request):
    return metro_query(request.query_params)


@app.post("/api/metro")
def metro_replay(payload: dict):
    return metro_frame(payload)
