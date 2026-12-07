# NodeWatch

NodeWatch é um projeto de estudo sobre agentes de monitoramento e sistemas
distribuídos. O coletor mede CPU, memória RAM, disco e tempo de
atividade da máquina local e imprime uma linha de JSON por amostra.
Com `--url-api`, ele grava amostras pendentes no SQLite e as envia por HTTP.
A API grava as amostras no PostgreSQL e reconhece reenvios pelo `sample_id`.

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
{"sample_id": "459390e8-051b-4c35-975f-d1507bd10695", "cpu_pct": 6.5, "ram_pct": 59.8, "disk_pct": 59.2, "uptime_s": 11053, "collected_at": "2026-12-06T23:37:06.314301+00:00", "agent_id": "7c3e0e35-c50c-4f07-b437-4b4ad7fa47e3"}
```

| Campo | O que representa |
| --- | --- |
| `sample_id` | UUID v4 gerado para cada amostra e reutilizado em todas as tentativas de envio. |
| `cpu_pct` | Utilização agregada das CPUs lógicas em uma janela de dois segundos, em porcentagem. |
| `ram_pct` | Porcentagem da RAM em uso, calculada a partir da memória total e da memória disponível. |
| `disk_pct` | Porcentagem de uso do sistema de arquivos montado em `/`. |
| `uptime_s` | Segundos inteiros desde a inicialização do sistema. |
| `collected_at` | Horário da coleta em UTC, no formato ISO 8601. |
| `agent_id` | UUID v4 persistente do coletor que enviou a amostra. |

As métricas são coletadas com `psutil`.

## Enviar amostras para a API local

Para rodar a API, instale Docker com Docker Compose. Na raiz do repositório,
crie um arquivo `.env` com as variáveis abaixo e escolha uma senha local.
Use uma porta livre no host se a `5432` já estiver ocupada.

```dotenv
POSTGRES_USER=nodewatch
POSTGRES_DB=nodewatch
POSTGRES_PASSWORD=troque-esta-senha-local
POSTGRES_PORT=5432
```

Suba o PostgreSQL, aplique as migrações e inicie a API com o Uvicorn.

```sh
docker compose up -d --wait db
uv run --env-file .env alembic upgrade head
uv run --env-file .env uvicorn nodewatch.api:app --host 127.0.0.1 --port 8000
```

Em outro terminal, rode o coletor com a URL completa do endpoint.

```sh
uv run nodewatch --url-api http://127.0.0.1:8000/v1/samples
```

A cada ciclo, o coletor imprime a amostra, grava-a em `my_database.db` no
diretório de trabalho e envia os mesmos dados para `POST /v1/samples`. O HTTPX
espera até 2 segundos para abrir a conexão e até 5 segundos por um trecho da
resposta. Timeouts e erros de conexão permitem até três tentativas, contando a
primeira. As pausas são de 0,5 s antes da segunda e 1 s antes da terceira.
Erros de status HTTP encerram o envio daquela amostra.

O coletor remove a linha do SQLite quando recebe a confirmação da API. Se o
envio falhar, a linha fica no arquivo. Ao iniciar com `--url-api`, o coletor
tenta enviar a pendência mais antiga antes de começar as novas coletas.
Inicie-o no mesmo diretório para recuperar essa fila. Coletores iniciados no
mesmo diretório compartilham o arquivo. O modo de coleta local funciona sem
PostgreSQL e sem criar a fila SQLite.

### Testar validação e idempotência

Os três percentuais devem ficar entre 0 e 100, inclusive, e `uptime_s` deve ser
um inteiro maior ou igual a zero. A API exige UUID v4 em `sample_id` e
`agent_id`, e um fuso horário em `collected_at`.

| Resposta | Resultado |
| --- | --- |
| `201 Created` | A API gravou uma amostra nova e retorna `replayed: false`. |
| `200 OK` | A API reconheceu o mesmo `sample_id` com os mesmos dados e retorna `replayed: true`. |
| `409 Conflict` | O `sample_id` já pertence a uma amostra com dados diferentes. A linha original é preservada. |
| `422 Unprocessable Entity` | A amostra não passou na validação. |

Com a API rodando, gere uma amostra com um ID novo e envie-a duas vezes.

```sh
amostra=$(uv run python -c 'import json, uuid; from nodewatch.main import coletar_metricas; print(json.dumps(coletar_metricas(str(uuid.uuid4()))))')
url=http://127.0.0.1:8000/v1/samples
curl -i "$url" -H 'Content-Type: application/json' -d "$amostra"
curl -i "$url" -H 'Content-Type: application/json' -d "$amostra"
```

O primeiro `POST` retorna `201` e o segundo retorna `200`. Para obter `409`,
edite um percentual no JSON mantendo o `sample_id` e envie de novo. Para
obter `422`, envie um `cpu_pct` de `150` e confira `detail[0].loc` na resposta.

### Testar queda e retomada

Com um coletor rodando, pressione `Ctrl+C` no terminal do Uvicorn. Aguarde
uma coleta com falhas de conexão em `stderr` e encerre também o coletor.
Na raiz do repositório, consulte as amostras locais.

```sh
uv run python -m sqlite3 my_database.db 'SELECT sample_id, collected_at FROM amostras ORDER BY collected_at, sample_id;'
```

Suba a API novamente e rode o coletor no mesmo diretório com o mesmo
`--arquivo-id`. Ele tenta primeiro a pendência mais antiga com o ID original.
No log do Uvicorn, `201` indica a primeira gravação e `200` indica um reenvio
reconhecido. Repita a consulta ao SQLite para verificar a remoção da linha
confirmada.

## Consultar agentes

Cada amostra aceita com `201` ou `200` atualiza o `last_seen_at` do seu `agent_id` em memória,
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
