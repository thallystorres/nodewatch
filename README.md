# NodeWatch

NodeWatch é um projeto de estudo sobre agentes de monitoramento e sistemas
distribuídos. O coletor mede CPU, memória RAM, disco e tempo de
atividade da máquina local. Cada execução imprime uma amostra em JSON.

## Como rodar

Com [uv](https://docs.astral.sh/uv/) instalado, rode na raiz do repositório:

```sh
uv run nodewatch
```

## Exemplo de saída

```json
{"cpu_pct": 6.5, "ram_pct": 59.8, "disk_pct": 59.2, "uptime_s": 11053}
```

| Campo | O que mede |
| --- | --- |
| `cpu_pct` | Utilização agregada das CPUs lógicas em uma janela de dois segundos, em porcentagem. |
| `ram_pct` | Porcentagem da RAM em uso, calculada a partir da memória total e da memória disponível. |
| `disk_pct` | Porcentagem de uso do sistema de arquivos montado em `/`. |
| `uptime_s` | Segundos inteiros desde a inicialização do sistema. |

As métricas são coletadas com `psutil`. O programa encerra depois de
imprimir a amostra.
