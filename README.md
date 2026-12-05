# NodeWatch

NodeWatch é um projeto de estudo sobre agentes de monitoramento e sistemas
distribuídos. O coletor mede CPU, memória RAM, disco e tempo de
atividade da máquina local e imprime uma linha de JSON por amostra.
Com `--url-api`, ele também envia as amostras por HTTP.

## Como rodar

Com [uv](https://docs.astral.sh/uv/) instalado, rode na raiz do repositório.

```sh
uv run nodewatch
```

O intervalo padrão é de 5 segundos entre os inícios das coletas. Use
`uv run nodewatch --intervalo 10` para coletar a cada 10 segundos. O intervalo
deve ser um número inteiro positivo. Se um ciclo passar do horário da próxima
coleta, o agente pula os horários vencidos e retoma a cadência.

Pressione `Ctrl+C` para encerrar no terminal. Ao receber `SIGINT` ou `SIGTERM`,
o agente conclui o ciclo em andamento e registra o sinal em `stderr`. As
amostras JSON são escritas em `stdout`.

### Identidade do agente

Na primeira execução, o coletor gera um UUID v4 e salva o valor em um arquivo.
Ao reiniciar com o mesmo arquivo, o coletor reutiliza o UUID no campo
`agent_id` de cada amostra.

O caminho padrão é `agent_file` no diretório de trabalho. Use
`--arquivo-id <caminho>` para escolher outro arquivo com diretório pai já
existente. Use um caminho absoluto para preservar a identidade ao iniciar o
mesmo coletor de diretórios diferentes.

## Exemplo de saída

```json
{"cpu_pct": 6.5, "ram_pct": 59.8, "disk_pct": 59.2, "uptime_s": 11053, "agent_id": "7c3e0e35-c50c-4f07-b437-4b4ad7fa47e3"}
```

| Campo | O que representa |
| --- | --- |
| `cpu_pct` | Utilização agregada das CPUs lógicas em uma janela de dois segundos, em porcentagem. |
| `ram_pct` | Porcentagem da RAM em uso, calculada a partir da memória total e da memória disponível. |
| `disk_pct` | Porcentagem de uso do sistema de arquivos montado em `/`. |
| `uptime_s` | Segundos inteiros desde a inicialização do sistema. |
| `agent_id` | UUID v4 persistente do coletor que enviou a amostra. |

As métricas são coletadas com `psutil`.

## Enviar amostras para a API local

Na raiz do repositório, inicie a API FastAPI com o Uvicorn.

```sh
uv run uvicorn nodewatch.api:app --host 127.0.0.1 --port 8000
```

Em outro terminal, rode o coletor com a URL completa do endpoint.

```sh
uv run nodewatch --url-api http://127.0.0.1:8000/v1/samples
```

A cada ciclo, o coletor imprime a amostra e envia os mesmos dados para
`POST /v1/samples`. O HTTPX tem um limite de 2 segundos para abrir a conexão e
de 5 segundos para cada espera por dados da resposta.

### Testar a validação

Os três percentuais devem ficar entre 0 e 100, inclusive, e `uptime_s` deve ser
um inteiro maior ou igual a zero. A API exige um UUID v4 em `agent_id`. Com a
API rodando, envie uma amostra válida e outra com `cpu_pct` acima do limite.

```sh
curl -i http://127.0.0.1:8000/v1/samples \
  -H 'Content-Type: application/json' \
  -d '{"cpu_pct":7.7,"ram_pct":59.0,"disk_pct":59.9,"uptime_s":2980,"agent_id":"7c3e0e35-c50c-4f07-b437-4b4ad7fa47e3"}'

curl -i http://127.0.0.1:8000/v1/samples \
  -H 'Content-Type: application/json' \
  -d '{"cpu_pct":150,"ram_pct":59.0,"disk_pct":59.9,"uptime_s":2980,"agent_id":"7c3e0e35-c50c-4f07-b437-4b4ad7fa47e3"}'
```

O primeiro envio recebe `200 OK` e a API devolve a amostra. O segundo recebe
`422`, com `detail[0].loc` igual a `["body", "cpu_pct"]`.

### Testar queda e retomada

Com o coletor rodando, pressione `Ctrl+C` no terminal do Uvicorn. O coletor
continua imprimindo amostras em `stdout` e registra `ConnectError` com
`Connection refused` em `stderr`. Inicie o Uvicorn novamente. Os próximos
envios voltam a aparecer no terminal da API com `200 OK`.

## Consultar agentes

Cada amostra válida atualiza o `last_seen_at` do seu `agent_id` em memória,
com a hora UTC do servidor. Após reiniciar a API, a lista começa vazia e ganha
entradas conforme os agentes enviam novas amostras válidas.

| Consulta | Resposta |
| --- | --- |
| `GET /v1/agents` | Lista de agentes com `agent_id`, `last_seen_at` e `status`. |
| `GET /v1/agent?agent_id=<UUID>` | Dados de um agente. Retorna `404` para um UUID v4 desconhecido e `422` para um identificador inválido. |

A API calcula o status na hora da consulta. Até 15 segundos desde a última
amostra válida, o agente aparece como `ativo`. Acima de 15 segundos, aparece
como `silencioso`. Com intervalos de coleta maiores que 15 segundos, o agente
pode ficar silencioso entre dois envios programados.

### Testar com dois coletores

Com a API rodando, crie o diretório de identidades na raiz do repositório.

```sh
mkdir -p .nodewatch
```

Na raiz do repositório, rode cada comando em um terminal diferente para que
cada coletor use seu próprio arquivo de identidade.

```sh
uv run nodewatch --arquivo-id .nodewatch/agente-a.id --url-api http://127.0.0.1:8000/v1/samples
```

```sh
uv run nodewatch --arquivo-id .nodewatch/agente-b.id --url-api http://127.0.0.1:8000/v1/samples
```

Depois da primeira amostra dos dois coletores, consulte a lista e os dados do
agente A.

```sh
curl -sS http://127.0.0.1:8000/v1/agents
curl -sS --get http://127.0.0.1:8000/v1/agent \
  --data-urlencode "agent_id=$(cat .nodewatch/agente-a.id)"
```

Pare o coletor A com `Ctrl+C`. Depois de mais de 15 segundos desde a última
amostra dele, consulte a lista de novo. O agente A deve aparecer como
`silencioso` enquanto B segue `ativo`. Por exemplo, uma consulta do laboratório
retornou os horários abaixo em UTC.

```json
[
  {
    "agent_id": "ae0b045c-74a5-4e8c-b8a9-08e7f12dce63",
    "last_seen_at": "2026-12-05T00:15:12.970419Z",
    "status": "silencioso"
  },
  {
    "agent_id": "1ee40556-f036-4903-961f-28b6db4ebc04",
    "last_seen_at": "2026-12-05T00:15:27.956238Z",
    "status": "ativo"
  }
]
```

Reinicie A com o mesmo `--arquivo-id`. Assim que a API receber uma nova amostra
válida, o mesmo UUID deve voltar a aparecer como `ativo` com um novo
`last_seen_at`.

## Serviço de usuário no systemd

No Linux com systemd, rode `uv sync` na raiz do projeto para preparar o ambiente
`.venv`. Salve a unidade abaixo em `~/.config/systemd/user/nodewatch.service` e
substitua `/caminho/absoluto/nodewatch` pelo caminho do repositório.

```ini
[Unit]
Description=Coletor NodeWatch

[Service]
WorkingDirectory=/caminho/absoluto/nodewatch
ExecStart=/caminho/absoluto/nodewatch/.venv/bin/python -u /caminho/absoluto/nodewatch/.venv/bin/nodewatch --intervalo 5
Restart=on-failure
```

Inicie o serviço e confira seu estado e as últimas amostras no journal.

```sh
systemctl --user daemon-reload
systemctl --user start nodewatch.service
systemctl --user status nodewatch.service --no-pager
journalctl --user-unit=nodewatch.service -n 15 --no-pager
```

Para testar o encerramento limpo, rode os comandos abaixo depois que a primeira
amostra aparecer. O journal deve registrar `NodeWatch encerrando após receber
SIGTERM.` e a parada do serviço.

```sh
systemctl --user stop nodewatch.service
journalctl --user-unit=nodewatch.service -n 15 --no-pager
```
