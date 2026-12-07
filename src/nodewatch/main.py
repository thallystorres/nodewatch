import argparse
import datetime
import json
import pathlib
import signal
import sqlite3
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


def inicializar_banco():
    create_table_query = """
                CREATE TABLE IF NOT EXISTS amostras (
                sample_id TEXT PRIMARY KEY NOT NULL,
                cpu_pct REAL NOT NULL,
                ram_pct REAL NOT NULL,
                disk_pct REAL NOT NULL,
                uptime_s INTEGER NOT NULL,
                collected_at TEXT NOT NULL,
                agent_id TEXT NOT NULL
            );
            """

    with sqlite3.connect("my_database.db") as conn:
        cursor = conn.cursor()
        cursor.execute(create_table_query)
        conn.commit()


def salvar_amostras_pendentes(amostra: dict):
    insert_amostra_query = """
        INSERT INTO amostras (sample_id, cpu_pct, ram_pct, disk_pct, uptime_s, collected_at, agent_id)
        VALUES(:sample_id, :cpu_pct, :ram_pct, :disk_pct, :uptime_s, :collected_at, :agent_id
    );
    """

    with sqlite3.connect("my_database.db") as conn:
        cursor = conn.cursor()

        cursor.execute(insert_amostra_query, amostra)

        conn.commit()


def remover_amostra_pendente(sample_id: str):
    delete_amostra_query = """
        DELETE FROM amostras WHERE sample_id = :sample_id;
    """

    with sqlite3.connect("my_database.db") as conn:
        cursor = conn.cursor()
        cursor.execute(delete_amostra_query, {"sample_id": sample_id})
        conn.commit()


def buscar_amostra_pendente():
    select_amostra_pendente_query = """
        SELECT * FROM amostras ORDER BY collected_at, sample_id LIMIT 1;
    """

    with sqlite3.connect("my_database.db") as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(select_amostra_pendente_query)
        row = cursor.fetchone()
        amostra = dict(row) if row is not None else None

    return amostra


def envia_amostra(url_api: str, amostra: dict) -> bool:
    tentativas = 0
    while tentativas < 3:
        try:
            if tentativas:
                time.sleep(0.5 * tentativas)
            resposta = httpx.post(
                url_api,
                json=amostra,
                timeout=httpx.Timeout(5.0, connect=2.0),
            )
            resposta.raise_for_status()
            return True
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            print(f"Falha no envio ({type(exc).__name__}): {exc}", file=sys.stderr)
            tentativas += 1
        except httpx.HTTPError as exc:
            print(f"Falha no envio ({type(exc).__name__}): {exc}", file=sys.stderr)
            return False
    return False


def main():
    args = get_args()
    agent_id = carregar_ou_criar_id(args.arquivo_id)
    intervalo = args.intervalo
    proximo_inicio = time.monotonic()

    try:
        if args.url_api:
            inicializar_banco()
            if executando:
                pendente = buscar_amostra_pendente()
                if pendente is not None and envia_amostra(args.url_api, pendente):
                    remover_amostra_pendente(pendente["sample_id"])

        while executando:
            espera = proximo_inicio - time.monotonic()
            while executando and espera > 0:
                time.sleep(min(espera, 0.2))
                espera = proximo_inicio - time.monotonic()

            if not executando:
                break

            amostra = coletar_metricas(agent_id)
            print(json.dumps(amostra))

            if args.url_api:
                salvar_amostras_pendentes(amostra)
                if envia_amostra(args.url_api, amostra):
                    remover_amostra_pendente(amostra["sample_id"])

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
