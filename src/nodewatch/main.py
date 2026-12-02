import argparse
import json
import signal
import sys
import time

import psutil

executando = True
sinal_recebido: int | None = None


def tratador_sigterm(signum, frame):
    global executando, sinal_recebido
    sinal_recebido = signum
    executando = False


signal.signal(signal.SIGTERM, tratador_sigterm)
signal.signal(signal.SIGINT, tratador_sigterm)


def get_intervalo() -> int:
    parser = argparse.ArgumentParser(
        description="Script para coleta de métricas do servidor"
    )
    parser.add_argument(
        "--intervalo", type=int, default=5, help="Intervalo de cada coleta"
    )
    args = parser.parse_args()
    if args.intervalo < 1:
        parser.error("O intervalo deve ser de no mínimo um segundo")
    return args.intervalo


def coletar_metricas() -> dict:
    metricas = {}
    metricas["cpu_pct"] = psutil.cpu_percent(interval=2)
    metricas["ram_pct"] = psutil.virtual_memory().percent
    metricas["disk_pct"] = psutil.disk_usage("/").percent
    metricas["uptime_s"] = int(time.time() - psutil.boot_time())
    return metricas


def main():
    intervalo = get_intervalo()
    proximo_inicio = time.monotonic()

    try:
        while executando:
            espera = proximo_inicio - time.monotonic()
            while executando and espera > 0:
                time.sleep(min(espera, 0.2))
                espera = proximo_inicio - time.monotonic()

            if not executando:
                break

            print(json.dumps(coletar_metricas()))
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
