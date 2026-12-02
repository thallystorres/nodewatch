# NodeWatch

NodeWatch é um projeto de estudo sobre agentes de monitoramento e sistemas
distribuídos. O coletor mede CPU, memória RAM, disco e tempo de
atividade da máquina local e imprime uma linha de JSON por amostra.

## Como rodar

Com [uv](https://docs.astral.sh/uv/) instalado, rode na raiz do repositório.

```sh
uv run nodewatch
```

O intervalo padrão é de 5 segundos entre os inícios das coletas. Use
`uv run nodewatch --intervalo 10` para coletar a cada 10 segundos. O intervalo
deve ser um número inteiro positivo. Se uma coleta passar do horário da próxima,
o agente pula os horários vencidos e retoma a cadência.

Pressione `Ctrl+C` para encerrar no terminal. Ao receber `SIGINT` ou `SIGTERM`,
o agente conclui a coleta em andamento e registra o sinal em `stderr`. As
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
