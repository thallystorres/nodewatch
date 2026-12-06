from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response, status
from pydantic import UUID4, AwareDatetime, BaseModel, Field
from sqlalchemy import create_engine, text

from nodewatch.db import criar_url_do_banco


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = create_engine(criar_url_do_banco())
    ultimos_contatos: dict[UUID, datetime] = {}
    app.state.ultimos_contatos = ultimos_contatos
    try:
        yield
    finally:
        app.state.engine.dispose()


app = FastAPI(lifespan=lifespan)


class Amostra(BaseModel):
    sample_id: UUID4
    cpu_pct: float = Field(ge=0, le=100)
    ram_pct: float = Field(ge=0, le=100)
    disk_pct: float = Field(ge=0, le=100)
    uptime_s: int = Field(ge=0)
    collected_at: AwareDatetime
    agent_id: UUID4


class AmostraOut(Amostra):
    replayed: bool


class Agente(BaseModel):
    agent_id: UUID4
    last_seen_at: datetime
    status: str


def montar_agente(agent_id: UUID, last_seen_at: datetime, agora: datetime) -> Agente:
    tempo_sem_contato = agora - last_seen_at
    status = "ativo" if tempo_sem_contato <= timedelta(seconds=15) else "silencioso"
    return Agente(agent_id=agent_id, last_seen_at=last_seen_at, status=status)


def montar_amostra_normalizada(amostra: Amostra) -> dict:
    dados = amostra.model_dump()

    for campo in ("cpu_pct", "ram_pct", "disk_pct"):
        valor = Decimal(str(dados[campo]))
        dados[campo] = valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return dados


@app.post("/v1/samples")
def receber_amostra(
    amostra: Amostra, request: Request, response: Response
) -> AmostraOut:
    campos = ("agent_id", "cpu_pct", "ram_pct", "disk_pct", "uptime_s", "collected_at")
    dados = montar_amostra_normalizada(amostra)

    with request.app.state.engine.begin() as conexao:
        conexao.execute(
            text("""
                INSERT INTO agentes (agent_id, last_seen_at)
                VALUES (:agent_id, now())
                ON CONFLICT (agent_id) DO NOTHING;
                """),
            {"agent_id": amostra.agent_id},
        )
        resultado_insert = conexao.execute(
            text("""
                INSERT INTO amostras (sample_id, cpu_pct, ram_pct, disk_pct, uptime_s, agent_id, collected_at, received_at)
                VALUES (:sample_id, :cpu_pct, :ram_pct, :disk_pct, :uptime_s, :agent_id, :collected_at, now())
                ON CONFLICT (sample_id) DO NOTHING
                RETURNING sample_id;
                """),
            dados,
        )
        replayed = resultado_insert.scalar_one_or_none() is None
        if replayed:
            consulta = text("""
                SELECT cpu_pct, ram_pct, disk_pct, uptime_s,
                    agent_id, collected_at, received_at
                FROM amostras
                WHERE sample_id = :sample_id
            """)
            resultado = conexao.execute(consulta, {"sample_id": amostra.sample_id})
            gravada = resultado.mappings().one()
            mesma_amostra = all(gravada[campo] == dados[campo] for campo in campos)
            if not mesma_amostra:
                raise HTTPException(
                    status_code=409,
                    detail="Este sample_id já está associado a uma amostra com dados diferentes.",
                )

    request.app.state.ultimos_contatos[amostra.agent_id] = datetime.now(UTC)
    print(request.app.state.ultimos_contatos[amostra.agent_id])
    response.status_code = status.HTTP_200_OK if replayed else status.HTTP_201_CREATED
    return AmostraOut(**dados, replayed=replayed)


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
