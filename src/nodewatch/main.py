import argparse
import datetime
import json
import pathlib
import signal
import sys
import time
import uuid

import httpx
import psutil

executando = True
sinal_recebido: int | None = None


def carregar_ou_criar_id(caminho: pathlib.Path):
    try:
        return caminho.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        agent_id = str(uuid.uuid4())
        caminho.write_text(agent_id + "\n", encoding="utf-8")
        return agent_id


def tratador_sigterm(signum, frame):
    global executando, sinal_recebido
    sinal_recebido = signum
    executando = False


signal.signal(signal.SIGTERM, tratador_sigterm)
signal.signal(signal.SIGINT, tratador_sigterm)


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Script para coleta de métricas do servidor"
    )
    parser.add_argument(
        "--intervalo", type=int, default=5, help="Intervalo de cada coleta"
    )
    parser.add_argument(
        "--url-api",
        type=str,
        help="URL completa do endpoint de amostras",
    )
    parser.add_argument(
        "--arquivo-id",
        type=pathlib.Path,
        default=pathlib.Path("agent_file"),
        help="Caminho do arquivo de gravação",
    )
    args = parser.parse_args()
    if args.intervalo < 1:
        parser.error("O intervalo deve ser de no mínimo um segundo")
    return args


def coletar_metricas(agent_id: str) -> dict:
    metricas = {}
    metricas["sample_id"] = str(uuid.uuid4())
    metricas["cpu_pct"] = psutil.cpu_percent(interval=2)
    metricas["ram_pct"] = psutil.virtual_memory().percent
    metricas["disk_pct"] = psutil.disk_usage("/").percent
    metricas["uptime_s"] = int(time.time() - psutil.boot_time())
    metricas["collected_at"] = datetime.datetime.now(datetime.UTC).isoformat()
    metricas["agent_id"] = agent_id
    return metricas


def envia_amostra(url_api: str | None, amostra: dict):
    if url_api:
        try:
            resposta = httpx.post(
                url_api,
                json=amostra,
                timeout=httpx.Timeout(5.0, connect=2.0),
            )
            resposta.raise_for_status()
        except httpx.HTTPError as erro:
            print(f"Falha no envio ({type(erro).__name__}): {erro}", file=sys.stderr)


def main():
    args = get_args()
    agent_id = carregar_ou_criar_id(args.arquivo_id)
    intervalo = args.intervalo
    proximo_inicio = time.monotonic()

    try:
        while executando:
            espera = proximo_inicio - time.monotonic()
            while executando and espera > 0:
                time.sleep(min(espera, 0.2))
                espera = proximo_inicio - time.monotonic()

            if not executando:
                break

            amostra = coletar_metricas(agent_id)
            print(json.dumps(amostra))
            envia_amostra(args.url_api, amostra)
            fim_da_coleta = time.monotonic()
            proximo_inicio += intervalo
            while proximo_inicio < fim_da_coleta:
                proximo_inicio += intervalo
    finally:
        if sinal_recebido is not None:
            nome_sinal = signal.Signals(sinal_recebido).name
            print(f"NodeWatch encerrando após receber {nome_sinal}.", file=sys.stderr)


if __name__ == "__main__":
    main()
