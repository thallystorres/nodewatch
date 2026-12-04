from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI()


class Amostra(BaseModel):
    cpu_pct: float = Field(ge=0, le=100)
    ram_pct: float = Field(ge=0, le=100)
    disk_pct: float = Field(ge=0, le=100)
    uptime_s: int = Field(ge=0)


@app.post("/v1/samples")
def receber_amostra(amostra: Amostra) -> Amostra:
    return amostra
