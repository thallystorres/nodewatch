import json
import time

import psutil


def main():
    metricas = {}
    metricas["cpu_pct"] = psutil.cpu_percent(interval=2)
    metricas["ram_pct"] = psutil.virtual_memory().percent
    metricas["disk_pct"] = psutil.disk_usage("/").percent
    metricas["uptime_s"] = int(time.time() - psutil.boot_time())
    print(json.dumps(metricas))


if __name__ == "__main__":
    main()
