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
um inteiro maior ou igual a zero. Com a API rodando, envie uma amostra válida e
outra com `cpu_pct` acima do limite.

```sh
curl -i http://127.0.0.1:8000/v1/samples \
  -H 'Content-Type: application/json' \
  -d '{"cpu_pct":7.7,"ram_pct":59.0,"disk_pct":59.9,"uptime_s":2980}'

curl -i http://127.0.0.1:8000/v1/samples \
  -H 'Content-Type: application/json' \
  -d '{"cpu_pct":150,"ram_pct":59.0,"disk_pct":59.9,"uptime_s":2980}'
```

O primeiro envio recebe `200 OK` e a API devolve a amostra. O segundo recebe
`422`, com `detail[0].loc` igual a `["body", "cpu_pct"]`.

### Testar queda e retomada

Com o coletor rodando, pressione `Ctrl+C` no terminal do Uvicorn. O coletor
continua imprimindo amostras em `stdout` e registra `ConnectError` com
`Connection refused` em `stderr`. Inicie o Uvicorn novamente. Os próximos
envios voltam a aparecer no terminal da API com `200 OK`.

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
