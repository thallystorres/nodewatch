# NodeWatch

NodeWatch é um projeto de estudo sobre agentes de monitoramento e sistemas
distribuídos. Nesta primeira etapa, o coletor mede o uso de CPU da máquina
local e imprime uma amostra em JSON.

## Como rodar

Com [uv](https://docs.astral.sh/uv/) instalado, rode na raiz do repositório:

```sh
uv run nodewatch
```

Exemplo de saída:

```json
{"cpu_pct": 14.4}
```

`cpu_pct` representa a porcentagem de utilização agregada das CPUs lógicas
ao longo de dois segundos. A biblioteca `psutil` compara os tempos de CPU
no início e no fim desse intervalo. O valor varia com a atividade da
máquina. O programa encerra depois de imprimir a amostra.
