from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import UUID4, BaseModel, Field


@asynccontextmanager
async def lifespan(app: FastAPI):
    ultimos_contatos: dict[UUID, datetime] = {}
    app.state.ultimos_contatos = ultimos_contatos
    yield


app = FastAPI(lifespan=lifespan)


class Amostra(BaseModel):
    cpu_pct: float = Field(ge=0, le=100)
    ram_pct: float = Field(ge=0, le=100)
    disk_pct: float = Field(ge=0, le=100)
    uptime_s: int = Field(ge=0)
    agent_id: UUID4


class Agente(BaseModel):
    agent_id: UUID4
    last_seen_at: datetime
    status: str


def montar_agente(agent_id: UUID, last_seen_at: datetime, agora: datetime) -> Agente:
    tempo_sem_contato = agora - last_seen_at
    status = "ativo" if tempo_sem_contato <= timedelta(seconds=15) else "silencioso"
    return Agente(agent_id=agent_id, last_seen_at=last_seen_at, status=status)


@app.post("/v1/samples")
def receber_amostra(amostra: Amostra, request: Request) -> Amostra:
    request.app.state.ultimos_contatos[amostra.agent_id] = datetime.now(UTC)
    print(request.app.state.ultimos_contatos[amostra.agent_id])
    return amostra


@app.get("/v1/agent")
def informacoes_agente(agent_id: UUID4, request: Request) -> Agente:
    last_seen_at = request.app.state.ultimos_contatos.get(agent_id)
    if last_seen_at:
        agora = datetime.now(UTC)
        return montar_agente(agent_id, last_seen_at, agora)
    raise HTTPException(404, "O agente com esse identificador não foi encontrado.")


@app.get("/v1/agents")
def listar_agents(request: Request) -> list[Agente]:
    ultimos_contatos = request.app.state.ultimos_contatos
    agentes = []
    agora = datetime.now(UTC)
    for agent_id, last_seen_at in ultimos_contatos.items():
        agentes.append(montar_agente(agent_id, last_seen_at, agora))
    return agentes
