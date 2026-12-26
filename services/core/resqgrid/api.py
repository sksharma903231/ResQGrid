"""Local-only FastAPI adapter. Never deploy publicly without security review."""
from dataclasses import asdict
from threading import Lock
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field
from .domain import Observation, DomainError
from .simulation import load_fixture, observations, public_config
from .application import Session

app = FastAPI(title="ResQGrid SIMULATION ONLY", version="0.2.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
sessions: dict[str, Session] = {}
sessions_lock = Lock()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Seed(Strict):
    seed: int = Field(ge=0, le=2**31 - 1)


class Event(Strict):
    event_id: str
    incident_id: str
    source_id: str
    source_kind: str
    field: str
    value: str | int | bool
    occurred_s: int
    received_s: int


class Recommendation(Strict):
    expected_revision: int = Field(ge=0)


class Confirmation(Recommendation):
    recommendation_id: str
    confirmation_key: str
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


@app.post("/api/sessions/{session_id}/generate")
def generate(session_id: str, request: Seed):
    find(session_id)
    return {"events": [asdict(e) for e in observations(load_fixture(), request.seed)], "simulation": True}


@app.post("/api/sessions/{session_id}/incidents")
def ingest(session_id: str, request: Event):
    return find(session_id).ingest(Observation(**request.model_dump()))


@app.get("/api/sessions/{session_id}/incidents/{incident_id}")
def get_incident(session_id: str, incident_id: str):
    return find(session_id).snapshot(incident_id)


@app.post("/api/sessions/{session_id}/incidents/{incident_id}/recommend")
def recommendation(session_id: str, incident_id: str, request: Recommendation):
    return find(session_id).recommendation(incident_id, request.expected_revision)


@app.post("/api/sessions/{session_id}/incidents/{incident_id}/confirm")
def confirmation(session_id: str, incident_id: str, request: Confirmation):
    return find(session_id).confirm(incident_id, request.recommendation_id, request.expected_revision, request.confirmation_key, request.reason)
