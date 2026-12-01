import json

import psutil


def main():
    metricas_cpu = {}
    metricas_cpu["cpu_pct"] = psutil.cpu_percent(interval=2)
    print(json.dumps(metricas_cpu))


if __name__ == "__main__":
    main()
