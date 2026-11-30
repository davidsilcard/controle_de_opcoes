# Opções

Aplicação para controle de estratégias com opções, com foco didático para cliente leigo.
Arquitetura operacional consolidada em **PostgreSQL** para manter histórico único e consistente.

## Retomar a manutenção

- [AGENTS.md](AGENTS.md) orienta o Codex ao abrir uma conversa nesta pasta. O [guia de continuidade](docs/continuidade.md) reúne a arquitetura, as fontes dos dados, os contratos das telas e o procedimento de manutenção.
- [Estado operacional](docs/estado-operacional.md) registra as últimas verificações, as pendências e a evidência de cada uma.
- [Auditoria de novembro de 2026](docs/auditoria-novembro-2026.md) registra as notas conciliadas, as baixas executadas e as verificações pendentes.
- [Comparação com o controle documental](docs/auditoria-cruzada-planilha-2026-11-28.md) registra divergências entre a planilha, as notas e a aplicação publicada.

## Pré-requisitos

- Python 3.12+
- `uv`
- PostgreSQL acessível (rede + credenciais)

## Regra de evolucao por estrategia

Cada aba principal da aplicacao representa uma estrategia operacional com contrato funcional proprio, por exemplo `Covered Call`, `Cash-Covered Put`, `Fundamentus`, `DARF`, `Auditoria`, `Posicoes` e `Ranking`.

Regra do projeto:

- refatoracoes de UI, shell, partial, cache ou backend nao podem retirar funcionalidades existentes de uma estrategia;
- se a nova arquitetura ainda nao cobrir tudo, mantenha a implementacao especifica da aba ou duplique temporariamente o comportamento por estrategia;
- remocao de fluxo legado so deve acontecer depois que houver paridade funcional validada.

Na pratica, divida tecnica temporaria e preferivel a regressao operacional.

Suite minima de contrato por estrategia:

```bash
uv run pytest tests/test_strategy_contracts.py -q
```

Essa suite valida os blocos operacionais obrigatorios de `Ranking`, `Covered Call`, `Cash-Covered Put`, `Fundamentus`, `Posicoes`, `DARF` e `Auditoria`, para impedir que refatoracoes de layout ou carregamento progressivo apaguem partes da estrategia.

## Instalação

```bash
uv sync --locked --dev
```

O comando acima cria o `.venv` automaticamente e sincroniza as dependências do projeto e do grupo `dev` a partir do `uv.lock`.

Se quiser ativar o ambiente no PowerShell para rodar binários diretamente:

```powershell
.venv\Scripts\Activate.ps1
python -V
pytest -q
deactivate
```

Se o PowerShell responder que `uv` "is not recognized", o mais comum e a sessao atual ter sido aberta antes da instalacao do `uv`.
Feche e abra o terminal novamente. No Windows, o executavel costuma ficar em:

```text
C:\Users\SEU_USUARIO\.local\bin\uv.exe
```

Validacoes uteis no PowerShell:

```powershell
where.exe uv
Get-Command uv
```

Correcao temporaria para a sessao atual:

```powershell
$env:Path += ";$HOME\\.local\\bin"
uv --version
```

Se o terminal estava aberto antes da instalacao do `uv`, recarregue o `PATH` completo do Windows na sessao atual e ative o ambiente novamente:

```powershell
$env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [System.Environment]::GetEnvironmentVariable('Path', 'User')
& .\.venv\Scripts\Activate.ps1
uv --version
```

## Configuração de ambiente

Crie um `.env` com:

```bash
DATABASE_URL=postgresql://usuario:senha@host:5432/mercado-opcoes
OPCOES_PG_SCHEMA=admin
OPCOES_AUTH_SCHEMA=auth
OPCOES_SECRET_KEY=uma-chave-longa-unica-e-secreta
OPCOES_TEMP_PASSWORD_TTL_SECONDS=10800
OPCOES_EDGE_PUBLIC_BASE_URL=https://api.moven.cloud
```

Observacao:

- em producao, a aplicacao nao sobe se `OPCOES_SECRET_KEY` estiver ausente ou no valor padrao.
- para desenvolvimento local, defina uma chave propria mesmo em ambiente simples.
- para VPS com varias aplicacoes, prefira guardar segredos fora do projeto, por exemplo em `/etc/controle_de_opcoes/app.env`.
- na VPS, trate `/etc/controle_de_opcoes/app.env` como fonte oficial e evite manter `.env` com valores reais na raiz do projeto.
- `OPCOES_AUTH_SCHEMA` define o schema dedicado de autenticacao web, onde ficam `auth.web_users` e os dados de login.
- `OPCOES_TEMP_PASSWORD_TTL_SECONDS` ajusta por quanto tempo a senha temporaria continua valida antes de expirar no primeiro acesso.
- `OPCOES_EDGE_PUBLIC_BASE_URL` define a URL publica da edge usada pelo navegador para o `WebSocket`; em ambientes com Docker + proxy reverso, ela deve apontar para o host publico, por exemplo `https://api.moven.cloud`.
- opcionalmente, use `OPCOES_SHARED_SCHEMA` para separar a base compartilhada de mercado/configuracoes do schema operacional do usuario.
- se `OPCOES_SHARED_SCHEMA` nao for definido, a aplicacao usa `OPCOES_AUTOMATION_SCHEMA` e depois `OPCOES_PG_SCHEMA` como base compartilhada.

### Padrao recomendado para VPS com varias aplicacoes

Estrutura sugerida:

```text
/home/david/apps/controle_de_opcoes      -> codigo da aplicacao
/etc/controle_de_opcoes/app.env          -> segredos e configuracao de producao
/etc/systemd/system/opcoes-scrape.service
/etc/systemd/system/opcoes-scrape.timer
/etc/caddy/Caddyfile
```

Separacao de responsabilidades:

- `/home/david/apps/...`: codigo versionado e pasta `data/` da app
- `/etc/<app>/app.env`: segredos e parametros de producao
- `systemd`: jobs agendados e timers
- `Caddy`: dominio, HTTPS e roteamento por subdominio

Regra de precedencia recomendada:

- desenvolvimento local: use `./.env`
- producao na VPS: use `/etc/controle_de_opcoes/app.env`
- quando `OPCOES_APP_ENV_FILE` estiver definido, o loader Python passa a priorizar esse arquivo antes de tentar `./.env`
- na VPS, isso evita divergencia entre comandos `python -m ...` e os containers Docker

Exemplo de arquivo seguro de producao:

- `deploy/env/app.env.example`

Alternativa sem `DATABASE_URL`:

```bash
POSTGRES_DB=mercado-opcoes
POSTGRES_USER=usuario
POSTGRES_PASSWORD=senha
DB_HOST=host
DB_PORT=5432
OPCOES_PG_SCHEMA=admin
```

## Comandos principais

### Diagnóstico de banco

```bash
uv run python -m opcoes.cli db check
```

### Otimizacao do schema PostgreSQL

```bash
uv run python -m opcoes.cli db optimize --username admin
```

Use este comando depois de preparar um usuario/schema novo ou apos uma migracao integral, para criar os indices recomendados e reduzir a latencia de leitura.

### Scrape diário

```bash
uv run python -m opcoes.cli scrape
```

Exemplo com proxy e navegador visível:

```bash
uv run python -m opcoes.cli scrape \
  --headful \
  --goto-timeout 90000 \
  --proxy-server http://192.168.21.246:3128 \
  --proxy-username seu_usuario \
  --proxy-password sua_senha
```

O scraper usa:

- PostgreSQL para snapshots e dados funcionais.
- PostgreSQL também para os históricos de métricas (`iv_history` e `flow_history`).
- arquivo local de checkpoint (`.checkpoint.json`) apenas para retomada de execução.

Com isso, o runtime oficial não deve mais criar `iv_history.db`/`flow_history.db`.
Persistências de ranking/decisão e cálculo fiscal (DARF) também rodam no backend principal (PostgreSQL).

### Exportar snapshot para CSV

```bash
uv run python -m opcoes.cli snapshot export --output data/opcoes_latest.csv
```

Opcional:

```bash
uv run python -m opcoes.cli snapshot export --output data/opcoes_latest.csv --date 2026-03-02
```

### Fundamentus

```bash
uv run python -m opcoes.cli fundamentus
uv run python -m opcoes.cli fundamentus-filter
```

O coletor valida o contrato dos cabeçalhos da tabela publicada pelo Fundamentus. As colunas são lidas pelo nome, não pela posição; se uma coluna obrigatória sumir, duplicar ou surgir sem mapeamento, o comando falha sem gravar o snapshot. Assim uma mudança da fonte não contamina o ranking, a lista de ações aprovadas ou as oportunidades de `PUT`.

Snapshots já identificados como inválidos permanecem preservados para auditoria, mas deixam de participar da estratégia:

```bash
uv run python -m opcoes.cli fundamentus-integrity list
uv run python -m opcoes.cli fundamentus-integrity quarantine \
  --from-date 2026-05-04 \
  --to-date 2026-07-20 \
  --reason "Colunas deslocadas pela inclusão de Mrg Bruta na fonte"
```

Use a quarentena somente com uma causa comprovada. Uma nova coleta válida para a mesma data restaura automaticamente esse snapshot para uso na estratégia.

Em uma correção de dados na VPS, gere antes uma exportação lógica do intervalo afetado e guarde-a fora do worktree, em `/home/david/backups/controle_de_opcoes/`, com permissões restritas. O repositório `/home/david/apps/controle_de_opcoes` deve permanecer limpo para que deploys e auditorias Git não confundam backup com código.

Na interface web, a aba `Fundamentus` voltou a exibir o painel completo mesmo com carregamento progressivo:

- tabela detalhada das acoes aprovadas e reprovadas com filtros por coluna e ordenacao;
- quadro de oportunidades de `PUT` com score, perfil e execucao;
- cards de entradas/saidas entre snapshots, ranking historico e divisao por setor.

A aba usa a largura disponível do monitor. As tabelas mantêm cabeçalho,
filtros e Papel fixos durante a rolagem. A visão inicial preserva todas as
colunas. O gráfico de setores também se adapta a telas estreitas e zoom.
As tabelas oferecem 27 indicadores e 13 colunas de PUT; `Essenciais` e `Escolher colunas`
permitem simplificar a leitura. A preferência de colunas fica neste navegador,
separada por tabela. Filtros de uma coluna oculta continuam aplicados e aparecem
em botões que permitem removê-los. `Limpar filtros da tabela` remove apenas os
filtros locais; não muda Aprovadas/Reprovadas/Todas nem as regras do snapshot.

Para compartilhar os dados:

1. Filtre/classifique e, se desejar, marque as linhas.
2. Confira `Linhas para copiar` e `Colunas para copiar`. Sem seleção, a saída usa
   todas as linhas filtradas do conjunto carregado; com seleção, usa somente
   selecionadas dentro dos filtros, na ordem atual. Linhas selecionadas fora do
   filtro são indicadas e não entram silenciosamente na saída.
3. `Copiar para planilha` produz texto tabulado com cabeçalhos, adequado ao
   **Google Planilhas com localidade Brasil**, vírgula decimal e percentuais.
   Cole em uma célula vazia. A localidade da planilha deve corresponder ao
   formato brasileiro para os números serem reconhecidos corretamente.
4. `Copiar texto` produz blocos por ativo para colar no WhatsApp, com datas de
   referência; nas PUTs preserva também vencimento, fonte e execução.
5. `Exportar CSV` baixa o mesmo recorte em UTF-8, com ponto e vírgula. Na
   importação no Google Planilhas, escolha esse separador e localidade Brasil.

A cópia automática depende do navegador/contexto seguro (HTTPS). Se for
negada, a tela apresenta o texto selecionado para cópia manual, sem indicar
sucesso indevido. Zero, negativos e percentuais são preservados; ausências
ficam vazias na planilha. Campos textuais que poderiam virar fórmulas são
tratados como texto. A exportação respeita data/status/limite e deduplicação
da visão carregada; não é uma exportação completa do banco de dados.

O [plano de execução e critérios de aceite](docs/plano-ux-fundamentus.md)
registra o escopo e a validação. Os testes de navegador usam os templates e
assets reais, dados fictícios e uma cópia do Bootstrap 5.3.3 exclusivamente em
`tests/assets/`, preservando sua licença. Não consultam banco nem CDNs.

```powershell
uv run playwright install chromium
uv run pytest tests/test_fundamentus_table_ui.py -q
```

No CI, Chromium é instalado e esses testes são obrigatórios; não podem ser
ignorados por falta de navegador. Testes locais sem Chromium instalado informam
skip; isso não substitui o CI completo em PostgreSQL descartável.

O quadro de PUTs usa o **próximo vencimento mensal ainda negociável**, pela
data/hora atual de São Paulo, e não o mês seguinte à data do snapshot. No dia
do vencimento, avança para a próxima série às 15h45 (encerramento das séries
vincendas na grade B3 consultada). Opções semanais não substituem a série mensal.
Outubro de 2026: 16/10; novembro: 19/11, não o feriado de 20/11.

`opcoes/market_calendar.py` preserva o calendário B3 conferido em 05/10/2026,
com cobertura de abril/2026 até a sessão de 17/12/2027, fonte e grade horária.
Antes do fim dessa cobertura, e sempre que a B3 alterar datas ou horários,
revise o módulo contra as fontes oficiais, amplie os testes e publique pelo
release normal. Fora da cobertura, a tela bloqueia a seleção com aviso:
não inventa vencimentos. O fuso UTC-3 vigente em São Paulo também deve ser
revisto se houver alteração legal. Não é preciso alterar posições existentes.

A UI distingue ausência de contratos no snapshot de contratos que não passaram
nos filtros, informa a data das cotações e sua defasagem. A seleção correta do
vencimento não garante oportunidades aprovadas nem cotações atuais.

Testes específicos de calendário, seleção, fontes antigas e mensagens:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_fundamentus_calendar.py tests/test_fundamentus_strategy.py tests/test_progressive_pages.py tests/test_strategy_contracts.py -q
```

O pipeline PostgreSQL e a auditoria visual da aba publicada continuam
obrigatórios antes de considerar o release concluído.

Quando não houver aprovadas, a tela informa o resultado dos filtros e direciona para a visão de reprovadas; ela não deve apresentar esse estado como funcionalidade "em construção". O indicador de dívida exibido é `Dívida/Patrimônio`, refletindo a métrica publicada pela fonte.

### Relatório / ranking

```bash
uv run python -m opcoes.cli report
```

Na interface web, a aba `Ranking diario` continua usando carregamento progressivo, mas voltou a preservar o painel completo da estrategia:

- `Top oportunidades`, `Top Apostas Racionais` e `Top Loterias`;
- `Watchlist`, recorrencia historica e segmentos por perfil;
- tabelas completas de posicoes reais/simuladas com totais e alertas.

### Posições

Na Covered Call, o filtro rápido e o painel usam o estoque consolidado para
cada ativo, inclusive quando o saldo cadastrado é zero. Uma CALL com data de
contrato já vencida e baixa em aberto recebe o aviso **Baixa pendente**. A
posição segue disponível para conciliação e a reserva permanece até a baixa.

O filtro da grade de posições não altera o quadro de estoque consolidado: total,
reservado e livre são calculados com todas as posições abertas, inclusive as
que não correspondem ao ticker pesquisado. Para uma nova Covered Call, confirme
também a cobertura na aba da estratégia antes de cadastrar.

Para cadastro e baixa reais, use os formulários autenticados da estratégia e
de Posições. Os comandos `position add` e `position close` abaixo são legados:
o cadastro direto não usa o fluxo de recibo do formulário e a baixa sincroniza
o efeito financeiro depois de gravar a posição.

```bash
uv run python -m opcoes.cli position add --ticker PETR4 --underlying PETR4 --trade-date 2026-03-02 --qty 100 --price 34.10 --fees 2.5 --side long
uv run python -m opcoes.cli position list
uv run python -m opcoes.cli position close --id 1 --exit-date 2026-03-10 --price 35.20
```

Cadastro manual de venda de opcao pela nota de corretagem:

```bash
uv run python -m opcoes.cli position add --ticker BBASP226 --underlying BBAS3 --trade-date 2026-03-23 --qty 400 --price 0.20 --fees 0.19 --side short
```

Depois do cadastro, recalcule o premio/DARF na tela de posicoes e valide em `/audit` se o premio liquido bate com a nota.

Na interface, a tela `Covered Call` passou a destacar o estoque consolidado por ativo com total, reservado e livre. O campo de vinculacao legada continua disponivel apenas como compatibilidade historica para posicoes antigas, nao como referencia principal para novas vendas cobertas.

Fluxo operacional novo para garantia de `Covered Call`:

- o cliente nao precisa mais lancar compras separadas da mesma acao para montar a garantia.
- a tela `Covered Call` agora tem um formulario proprio para salvar o `estoque consolidado` por ativo e por modo (`real` ou `simulado`).
- o usuario informa manualmente `quantidade atual` e `preco medio`; a aplicacao usa esse saldo como fonte oficial da garantia.
- novas calls cobertas sao bloqueadas quando a quantidade vendida ultrapassa o saldo livre, com mensagem explicando o motivo.
- em `PUT` exercida em `Cash-Covered Put`, a aplicacao exige as despesas atribuidas a compra da nota, registra o debito total no caixa, inclui essas despesas no custo do estoque novo e sinaliza revisao do preco medio quando necessario.
- em `CALL` exercida, a aplicacao reduz o estoque consolidado automaticamente e gera um historico fechado para manter a trilha de auditoria/resultado.
- em `Cash-Covered Put` e `Covered Call`, os botoes `Exercido` e `Expirou` abrem uma confirmacao com data obrigatoria; sem data de vencimento/exercicio confirmada, a baixa e bloqueada para evitar registro no dia errado.
- no exercício de `Covered Call`, informe as despesas da venda somente quando a nota ou demonstrativo da corretora atribuir o valor àquela operação; elas entram no resultado realizado e na DARF. Quando a nota não tiver despesas, informe `0,00`.
- no exercício de `Cash-Covered Put`, informe as despesas da compra somente quando a nota ou demonstrativo da corretora atribuir o valor àquela operação. Elas aumentam o custo de aquisição das ações e o débito de caixa.
- se uma nota agrupar exercícios de mais de uma posição sem demonstrar o rateio, registre o total uma única vez no ledger como `SHARED_NOTE_FEE`, associe a referência da nota em cada posição e mantenha os ciclos em conferência. Não distribua o custo por quantidade, financeiro ou outra estimativa.

Apuração de desempenho das estratégias:

- a aba `/performance` separa `Cash-Covered Put` e `Covered Call`; resultado conhecido, contrato, base de retorno, vínculo de estoque e custo compartilhado são estados independentes. Um campo documental ausente não apaga o resultado já registrado.
- a seção adicional `Ciclo Wheel` não soma os totais dessas duas estratégias. Ela registra explicitamente a PUT de origem, a aquisição das ações, as CALLs, a saída das ações e despesas documentadas para evitar duplicidade quando o PM do estoque já foi ajustado por prêmios anteriores.
- quando o exercício da PUT entrou apenas no estoque consolidado, a aquisição do Wheel aponta para o evento `PUT_ASSIGNMENT` correspondente, e não cria uma posição artificial de ação. O vínculo exige a própria PUT exercida, ativo-base, modo, data e quantidade idênticos.
- o resultado Wheel é `prêmios líquidos + venda líquida das ações - aquisição - recompras - despesas`. DARF permanece separada; em ciclo aberto a tela mostra apenas o fluxo acumulado e o capital aplicado, nunca um resultado realizado ou retorno antes da saída das ações.
- cada vínculo guarda posição ou evento de estoque, quantidade, modo e fonte. A aplicação bloqueia mistura Real/Simulado, posição ou evento acima da quantidade disponível em ciclos, saída acima da aquisição e CALL exercida acima do estoque do ciclo. Em ambiguidade, o ciclo fica em conferência: não há associação por cotação ou suposição.
- para históricos, primeiro execute o dry-run abaixo e guarde o relatório. Ele só considera cadeias legadas com ativo, modo, quantidade e cronologia inequívocos; a repetição com `--apply` é idempotente e não altera posições, estoque, ledger ou DARF.

```bash
uv run python -m opcoes.cli repair wheel-cycle-backfill
uv run python -m opcoes.cli repair wheel-cycle-backfill --apply
uv run python -m opcoes.cli repair wheel-cycle-backfill --put-position-id <id-put>
uv run python -m opcoes.cli repair wheel-cycle-backfill --put-position-id <id-put> --apply
```

- para corrigir somente uma PUT confirmada, use sempre `--put-position-id` primeiro no dry-run e depois com `--apply`; isso impede que um backfill operacional crie ciclos para outros históricos elegíveis no mesmo momento.

- o resultado da opção vem exclusivamente do `REALIZED` do ledger. Em `Covered Call` exercida, o resultado da ação entra uma única vez, pelo histórico fechado vinculado à CALL; o prêmio é exibido como indicador e não é somado novamente.
- o resultado absoluto usa os lançamentos realizados e o vínculo de estoque quando aplicável. O retorno percentual exige somente resultado completo, base de retorno e vínculo; strike ou vencimento pendentes continuam visíveis na auditoria contratual, mas não apagam um retorno matematicamente calculável.
- em cada resultado, a tela informa sua procedência: `Cálculo conhecido` quando vem do razão financeiro, `Declaração manual` quando a garantia foi declarada, `Pendência documental` quando falta contrato e `Auditoria concluída sem prova` quando a busca já foi encerrada. Esses estados podem coexistir e não são prova de duplicidade.
- o indicador de cadastro contabiliza posições de PUT e CALL encerradas com contrato, base de retorno e vínculo preenchidos. Sem operações encerradas no modo selecionado, o cartão exibe esse estado. No Wheel, a contagem indica quantas pernas têm referência e, para ciclos abertos, o intervalo vai até o último evento vinculado.
- Desempenho mostra as despesas compartilhadas com vínculo verificado ao caixa e, para o histórico ainda em revisão, as referências de cadastro. As despesas vinculadas são exibidas por nota, com o ID do lançamento e as posições. No Wheel, a despesa relacionada aparece ao lado do ciclo. Resultados e retornos individuais são calculados antes desse custo sem rateio.
- `Pendências de cadastro por posição` mostra cada posição somente uma vez e identifica, separadamente, contrato, garantia e vínculo de estoque. Assim, duas pendências na mesma posição não sugerem dois registros. Cada confirmação de contrato exige a fonte usada naquele envio e pode ser parcial; os valores já confirmados não são regravados.
- confirmações de contrato, conclusão documental e reabertura bloqueiam a posição dentro da transação e usam uma gravação restrita aos metadados de desempenho. Esse fluxo não executa a atualização genérica, não sincroniza ledger e não altera estoque.
- A declaração de garantia não exige nota: na `Cash-Covered Put`, a aplicação deriva automaticamente `strike × quantidade`; na `Covered Call`, o valor histórico é preservado no cadastro ou declarado pelo usuário como `garantia_declarada_usuario`.
- declarar garantia não reabre uma auditoria documental concluída. Vincular a venda das ações de uma CALL exercida também é uma ação separada e não força nova gravação de contrato ou capital.
- quando uma busca documental foi concluída e strike ou vencimento continuam sem prova, use `Concluir auditoria`: a posição vai para `Auditoria concluída — campos sem comprovação`. O resultado e o retorno continuam obedecendo aos estados próprios; `Reabrir auditoria` só é necessário quando surgir uma fonte nova.
- novos cadastros de `Cash-Covered Put` e `Covered Call` preservam strike, vencimento, capital e referência do snapshot ou nota. Sem contrato confirmável, o cadastro é bloqueado. Covered Call também exige prêmio no caixa e PM consolidado confirmado.
- operações antigas sem contrato entram na fila documental ordenada por impacto financeiro. A aplicação não inventa strike ou vencimento; capital não é tratado como prova documental.
- `Opções.net` pode ser registrado como fonte de strike/vencimento. Quando houver ajuste do contrato durante sua vida, preserve a data e descreva se o valor é original ou final; um strike final atual não deve substituir silenciosamente o strike válido na abertura.

Na grade genérica de `Posições`, alterações financeiras continuam disponíveis por compatibilidade com o fluxo histórico de recompra, mas aparecem como `Salvar operação` com confirmação explícita. Alterar somente a observação não ressincroniza mais o ledger. Quando houver mudança financeira, posição e efeitos no ledger são gravados na mesma transação: em caso de falha, nenhuma metade fica persistida.

O botão `Histórico` de cada posição abre uma consulta somente leitura das revisões preservadas, com data, responsável, motivo e valores antes/depois. Ele não é um atalho para corrigir operações de estratégia: Cash-Covered Put, Covered Call e Wheel continuam exigindo seus fluxos próprios para não separar caixa, estoque e resultado.

Para as opções compradas encerradas por nota, Posições e Auditoria conferem o débito de abertura, o crédito na liquidação e o resultado na data da venda. A compra usa a quantidade e a taxa originais. A saída usa a quantidade vendida e a respectiva despesa. O resumo de baixas em Posições mostra o resultado após taxas individuais, conforme o período e os filtros aplicados.

Em Desempenho, use `Revisar evidência do contrato` para registrar o campo, estado, data, fonte e motivo de uma revisão. O histórico da posição preserva a revisão anterior. No Wheel, a mesma ressalva fica junto da referência da perna. Para revisão histórica por comando, use `repair contract-field-review --help`. Gere a prévia antes de acrescentar `--apply`.

`repair shared-note-link --help` mostra como vincular uma despesa já existente às posições da nota. O comando confere o ID e o valor esperado do caixa e apresenta a prévia por padrão. `--apply` grava o vínculo. `--revert --apply`, com os mesmos dados da prévia, remove apenas o vínculo. O exercício de PUTs por nota registra esse vínculo na mesma transação da despesa.

Na aba Auditoria, `Ver diagnóstico JSON` abre a saída estruturada da mesma conferência, respeitando modo, posições encerradas e sessão autenticada. A resposta informa a versão do formato, posições e período avaliados, regras, valores, achados e evidências registradas.

Em `/audit`, o `Relatório de integridade` reúne os diagnósticos existentes em quatro grupos: lançamento órfão, possível duplicidade, estado incompatível e divergência financeira. Ele é somente leitura e orienta a conferência por posição; totais não devem ser ajustados diretamente. DARF sem rateio documental fica marcada como não verificável, não como divergência confirmada.

## Testes de integração PostgreSQL

O GitHub Actions executa a suíte completa em PostgreSQL descartável a cada envio para `main` e em pull requests. Assim, os testes marcados como `requires_postgres` deixam de ser ignorados na validação publicada. O comando de release abaixo consulta esse workflow no mesmo commit e bloqueia a VPS se ele não estiver verde.

O job usa explicitamente **Ubuntu 24.04**, compatível com o Playwright bloqueado
em `uv.lock`. A versão da distribuição é revisada junto com a compatibilidade
das dependências. O alias `ubuntu-latest` muda ao longo do tempo e causou falha
na instalação de Chromium quando passou a selecionar Ubuntu 26.04.
A [especificação SDD do ambiente de CI](docs/spec-ci-postgresql.md) registra
os requisitos, a decisão e os critérios de aceite.

Depois do push, na pasta do projeto, acompanhe a execução do commit enviado:

```powershell
$ciRun = gh run list --repo davidsilcard/controle_de_opcoes --workflow tests.yml --commit (git rev-parse HEAD) --limit 1 --json databaseId --jq '.[0].databaseId'
gh run watch $ciRun --repo davidsilcard/controle_de_opcoes --exit-status
```

Aguarde a execução aparecer no GitHub antes de consultar seu número. Em falha,
consulte a etapa com erro usando o número obtido acima:

```powershell
gh run view $ciRun --repo davidsilcard/controle_de_opcoes --log-failed
```

### Publicação a partir do computador pessoal

Uma única vez neste computador, instale e autentique o GitHub CLI. A autenticação abre o navegador e não deve ter token copiado para o chat:

```powershell
winget install --id GitHub.cli
gh auth login --web --git-protocol https
```

Para cada publicação, depois de revisar, testar, fazer `commit` e `push` na `main`, execute somente:

```powershell
.\deploy\scripts\release.ps1
```

Esse comando recusa alterações locais, branch diferente de `main`, commit ainda não enviado ou CI não aprovado. Em seguida ele chama exclusivamente `deploy/scripts/update-vps.sh` na VPS e confirma SHA, `/login` e `/health`. Não há opção para pular o CI ou substituir o deploy por comandos Docker manuais.

Em uma PUT exercida sobre estoque já existente, o PM passa a ser recalculado pelo custo ponderado do estoque anterior, valor do exercício e despesas de compra. Para corrigir um caso legado confirmado, use primeiro a simulação:

```bash
uv run python -m opcoes.cli repair cash-put-assignment-pm --put-position-id <id-put>
```

Após conferir PUT, evento `PUT_ASSIGNMENT`, quantidade final e PM proposto, repita com `--apply`. O comando recusa estoques que tiveram movimentos posteriores e altera somente o PM consolidado e o PM após o evento de estoque:

```bash
uv run python -m opcoes.cli repair cash-put-assignment-pm --put-position-id <id-put> --apply
```

Reparo histórico excepcional de taxa em `Covered Call`:

```bash
uv run python -m opcoes.cli repair covered-call-exercise-fee \
  --call-position-id <id-call> \
  --stock-position-id <id-acao> \
  --sale-fees <valor>
```

O comando acima é apenas simulação. Ele só aceita uma CALL exercida e confere o histórico fechado da ação, o evento `CALL_EXERCISE` e o único `SELL` correspondente. Depois de revisar os valores, repita a mesma linha com `--apply`. O reparo altera exclusivamente o caixa líquido do `SELL` e a taxa do evento de estoque; não altera quantidade, prêmio, DARF ou resultado fiscal da ação.

Reparo documental de contrato e garantia histórica:

```bash
uv run python -m opcoes.cli repair performance-evidence \
  --position-id <id> \
  --expected-ticker <ticker> \
  --contract-strike <strike> \
  --expected-expiry <YYYY-MM-DD> \
  --contract-source-ref "<fonte do strike>" \
  --capital-committed <valor> \
  --capital-source-ref "<fonte da garantia>"
```

Sem `--apply`, o comando só mostra a simulação. Ele confere ID, ticker, estratégia,
vencimento e valores já gravados; recusa substituir um strike ou garantia diferente.
Ao aplicar, grava somente metadados documentais e suas fontes — nunca caixa, estoque,
prêmio, DARF, quantidade ou datas. Use somente os campos que a evidência comprovar e
adicione `--apply` apenas depois de revisar a simulação.

Baixa e conferencia visual do resultado realizado:

- na tela `/positions`, preencha `Data saida`, `Preco saida` e `Motivo`, depois clique em `Salvar`.
- o painel `Resultados realizados` consolida lucro/prejuizo por ano e por mes, sempre restrito ao usuario autenticado.

### DARF

```bash
uv run python -m opcoes.cli tax --year 2026 --month 2
```

A partir da baixa da posicao:

- o resultado realizado passa a ser sincronizado no ledger para auditoria.
- a tela `/darf` passa a separar `provisao de caixa` de `DARF oficial do mes`.
- a geracao da DARF usa a apuracao mensal com compensacao de prejuizo e IRRF.

### Web app

```bash
uv run python -m opcoes.web
```

Atualizacao parcial da interface:

- a aplicacao continua em `Flask`, sem migracao para `React`.
- as telas `Posicoes` e `Covered Call` continuam server-rendered com `HTMX`, mas o contrato oficial dessas abas voltou a ser `scrape/snapshot`.
- os formularios `POST` continuam server-rendered, o que reduz risco operacional para cadastro, baixa e auditoria.
- os blocos principais continuam carregando via partial HTMX:
  - `/positions/partial/live`
  - `/covered-call/partial/live`
- as tentativas de cotacao ao vivo para opcoes foram removidas do fluxo principal porque a aplicacao e centrada em mercado de opcoes e o provider externo nao entrega confiabilidade suficiente para ticker de opcao.
- o navegador nao depende mais de `WebSocket` nem de `live_market.js` nessas duas abas principais.
- a edge e o bootstrap de mercado ao vivo permanecem apenas como infraestrutura auxiliar/diagnostica, fora do fluxo principal das estrategias.
- em VPS com Docker, mantenha `OPCOES_EDGE_BASE_URL` como endereco interno do container, por exemplo `http://edge:8001`, e configure `OPCOES_EDGE_PUBLIC_BASE_URL` com o host publico, por exemplo `https://api.moven.cloud`, para o browser receber um `wss://...` valido.
- a tabela editavel de `Posicoes` nao e mais recarregada pelo polling; o refresh automatico ficou restrito ao painel de monitoramento para evitar perda de digitacao em andamento.
- em `Covered Call`, o cadastro de estoque consolidado voltou a ficar visivel na pagina principal, enquanto o bloco HTMX atua como `painel por snapshot` somente leitura.
- em `Covered Call`, os quadros legados e financeiros agora ficam recolhidos em `Auditoria e detalhes operacionais`, evitando duplicidade visual entre o fluxo principal e a camada de conferência.
- em `Covered Call`, o resumo mensal de `premios liquidos` e `resultado liquido` voltou a ficar sempre visivel na pagina principal, mesmo quando nao existe call aberta no ativo.
- em `Covered Call`, o filtro rapido agora marca com selo `Aberta` os ativos da garantia que ja tem call em aberto, sem esconder o badge de quantidade consolidada.
- em `Covered Call` e `Cash-Covered Put`, os meses dos quadros financeiros passam a ser normalizados para `YYYY-MM`, evitando exibicoes truncadas como `2026-0`.
- a auditoria da `Covered Call` preserva o detalhamento rico de `calls em aberto`, incluindo `recompra`, `% do prêmio`, `extrínseco`, `% p/ 2x`, `P/L` e ações operacionais.
- quando existir call real em aberto, a auditoria da `Covered Call` abre automaticamente e destaca onde estao `recompra`, `P/L` e os botoes operacionais, para o usuario nao precisar procurar essas informacoes.
- a tela `Cash-Covered Put` agora ganhou um `Filtro rapido` com o mesmo padrao visual da `Covered Call`, listando apenas ativos com puts abertas e sinalizando cada um com selo `Aberta`.
- a tela `Posicoes` agora tem auditoria propria no bloco dinamico: ela compoe os guards de `cash_put`, `covered_call` e `ranking`, e adiciona regras transversais para impedir posicao fechada sem data, motivo ou preco sem justificativa objetiva.
- a edicao manual em `Posicoes` agora respeita um contrato de identidade por estrategia: operacoes de `cash_put`, `covered_call`, `ranking` e `estoque` nao podem trocar ticker, ativo, lado, quantidade, preco de entrada, data, modo real/simulado, vinculo legado ou estrategia pela tabela generica. Esse tipo de correcao deve passar pelo fluxo da estrategia ou por ajuste supervisionado.
- exercicio de `Cash-Covered Put` ou `Covered Call` nao pode mais ser encerrado pela tabela generica de `Posicoes`; use o botao da propria estrategia para que caixa, ledger e estoque sejam gravados juntos.
- o estoque usado como garantia de `Covered Call` deve ser mantido como saldo consolidado em `Posicoes`/`Covered Call`: informe somente ticker, quantidade total atual, PM informado, modo real/simulado, data de conferencia e observacao. Esse fluxo atualiza `equity_holdings`, registra evento `MANUAL_SET` e nao cria posicao nem ledger financeiro.
- consolidacoes tecnicas de estoque em `Covered Call`, como lote legado baixado por exercicio de CALL em outra posicao, so deixam de gerar alerta quando a posicao estiver documentada como consolidada e existir SELL real associado a CALL exercida no mesmo ativo/data.
- a tela `Auditoria` agora separa `BUY` de opcao comprada (`Ranking`) de `BUY` de recompra de opcao vendida, evitando classificar compra de CALL/PUT como recompra.
- a tela `Auditoria` agora reconcilia `SELL` no exercicio de `Covered Call`; quando a CALL e exercida, a venda das acoes precisa aparecer no ledger e bater com o evento de estoque `CALL_EXERCISE`.
- os paineis principais agora mostram explicitamente que os precos usados nessas abas sao `Snapshot`, preservando a leitura didatica e evitando prometer cotacao ao vivo que nao e confiavel para opcoes.
- quando o gateway informar timestamps com sufixo UTC (`Z`), a UI converte a exibicao para `America/Sao_Paulo`; o valor bruto do provider continua visivel para auditoria.

Suite focada para validar o contrato atual das abas principais:

```bash
uv run pytest tests/test_covered_call_live_market.py tests/test_positions_live_market_render.py tests/test_strategy_contracts.py -q
```

### Governanca de skills locais e subagentes

Convencao correta para este projeto:

- skills locais e especificas deste repositorio ficam em `./.agents/skills`
- cada skill usa a estrutura `./.agents/skills/<nome-da-skill>/SKILL.md` e `./.agents/skills/<nome-da-skill>/agents/openai.yaml`
- o caminho `agents/.agents/...` foi um artefato local legado e nao deve mais ser usado

Como regra pratica:

- se a skill vale so para este projeto, use `./.agents/skills`
- se a skill for global e reutilizavel em varios projetos, ela deve morar no ambiente global do Codex, nao dentro deste repositorio
- use o termo `skill local` para o pacote de instrucoes especializadas salvo no repositorio
- use o termo `subagente` apenas para uma execucao delegada em paralelo, quando realmente houver necessidade de dividir trabalho

As skills locais em `./.agents/skills` documentam um perfil recomendado de modelo e raciocinio. Como `openai.yaml` aqui e usado mais como metadata de interface, a recomendacao operacional fica registrada nas `SKILL.md`.

Onde colocar skills:

- skill local deste projeto: `C:\projetos-python\controle_de_opcoes\.agents\skills\<nome-da-skill>\`
- skill global reutilizavel em varios projetos: `C:\Users\david\.codex\skills\<nome-da-skill>\`
- caminho legado que nao deve mais ser usado: `C:\projetos-python\controle_de_opcoes\agents\.agents\...`

Exemplo local valido:

- `C:\projetos-python\controle_de_opcoes\.agents\skills\perito-mercado-opcoes\SKILL.md`
- `C:\projetos-python\controle_de_opcoes\.agents\skills\perito-mercado-opcoes\agents\openai.yaml`

Perfis adotados:

- `orquestrador`: `gpt-5.4` com `high`
- `arquiteto-software`: `gpt-5.4` com `high`
- `arquiteto-seguranca`: `gpt-5.4` com `high`
- `revisor-codigo`: `gpt-5.4` com `high`
- `revisor-seguranca`: `gpt-5.4` com `high`
- `diretor-ux`: `gpt-5.4-mini` com `medium`
- `diretor-frontend-ui`: `gpt-5.4-mini` com `medium`
- `perito-mercado-opcoes`: `gpt-5.4` com `high`

### Edge API publica

Servico separado para `api.moven.cloud`, com cache curto, bearer token e WebSocket:

```bash
uv run python -m opcoes.edge
```

Responsabilidades da edge:

- autenticar clientes publicos com bearer token
- consumir o `mt5-gateway` privado via HMAC
- cachear quotes por poucos milissegundos
- emitir tickets curtos para WebSocket

Variaveis minimas para a edge:

```bash
MT5_GATEWAY_BASE_URL=http://100.64.0.10:8000
MT5_GATEWAY_KEY_ID=edge=1
MT5_GATEWAY_SHARED_SECRET=troque-por-um-segredo-forte
MT5_GATEWAY_SCOPES=quotes:read,symbols:read
OPCOES_EDGE_API_TOKENS=excel=troque-este-token,app=troque-outro-token
```

Contrato atual do `mt5-gateway` consumido pela edge:

- autenticacao HMAC com `X-Key-Id`, `X-Timestamp`, `X-Nonce` e `X-Signature`
- `GET /ready` agora deve ser interpretado principalmente por `status`, `provider`, `connected` e `state`
- `mt5_connected` e `mt5_state` ainda podem aparecer, mas so como compatibilidade retroativa
- `POST /internal/v1/quotes/batch` pode retornar sucesso parcial; a edge preserva itens com erro no batch publico e cacheia apenas os itens validos
- `GET /internal/v1/metrics` fica disponivel para monitoramento do gateway privado
- `POST /internal/v1/orders/preview` e `POST /internal/v1/orders` podem responder `501 not_supported` nesta fase e nao devem ser tratados como fluxo operacional disponivel

Exemplo rapido de uso do cliente interno:

```python
from opcoes.mt5_gateway import Mt5GatewayClient

client = Mt5GatewayClient()
print(client.ready())
print(client.metrics())
print(client.get_quote("PETR4"))
print(client.get_quotes_batch(["PETR4", "VALE3"]))
```

Camada interna de market data ao vivo:

- a aplicacao web principal continua dona das formulas e das decisoes didaticas
- o gateway privado segue como fonte bruta de mercado, mesmo com backend local mudando de MT5 para `BTG Trader Desk`
- o `opcoes-edge` distribui quotes com cache curto e autenticacao interna
- a camada live ficou relegada a uso diagnostico/experimental
- `Posicoes` e `Covered Call` usam snapshots como fonte oficial para evitar regressao operacional em tickers de opcao

Variaveis opcionais para a camada live do backend:

```bash
OPCOES_EDGE_BASE_URL=http://127.0.0.1:8011
OPCOES_MARKET_DATA_TOKEN=token-interno-opcional
OPCOES_MARKET_DATA_TIMEOUT_SECONDS=15
OPCOES_MARKET_DATA_STALE_AFTER_SECONDS=60
OPCOES_PERF_TIMING_ENABLED=1
RANKING_CACHE_WARM_USERNAME=
OPCOES_STRATEGY_PAGE_CACHE_SECONDS=30
OPCOES_WEB_WORKERS=4
OPCOES_WEB_WORKER_CLASS=gthread
OPCOES_WEB_THREADS=4
OPCOES_WEB_TIMEOUT_SECONDS=120
```

Observacoes:

- se `OPCOES_MARKET_DATA_TOKEN` nao for definido, a aplicacao tenta reutilizar o token `app` de `OPCOES_EDGE_API_TOKENS`
- para backend via `BTG Trader Desk`, `OPCOES_MARKET_DATA_TIMEOUT_SECONDS=15` tende a ser um valor inicial mais seguro que `5`, porque alguns lotes parciais podem levar varios segundos antes de fechar com timeout por item
- a marcacao padrao usa `last` para acoes e regra hibrida para opcoes: `ask` em posicoes vendidas e `bid` em posicoes compradas, com fallback para `last`
- a UI principal das estrategias nao depende dessa camada live; nessas abas o rotulo esperado agora e `Snapshot`
- com `OPCOES_PERF_TIMING_ENABLED=1`, a app Flask emite `Server-Timing` nas respostas web e log estruturado `web_request_timing`
- `OPCOES_RANKING_CACHE_SECONDS` agora funciona como cache L1 em memoria + cache L2 persistido em PostgreSQL para a home de ranking
- `OPCOES_STRATEGY_PAGE_CACHE_SECONDS` controla o cache L1/L2 persistido das paginas cheias de estrategia, reduzindo o custo de troca entre abas
- `RANKING_CACHE_WARM_USERNAME` permite aquecer o cache persistido do ranking ao final do ciclo agendado para um usuario/schema especifico
- `OPCOES_WEB_WORKERS`, `OPCOES_WEB_WORKER_CLASS`, `OPCOES_WEB_THREADS` e `OPCOES_WEB_TIMEOUT_SECONDS` controlam o runtime do `gunicorn` no container `web`

Fluxo recomendado:

- `opcoes.moven.cloud` continua na app Flask
- `api.moven.cloud` publica a edge FastAPI
- a edge chama o gateway privado rodando na maquina Windows, agora podendo usar `BTG Trader Desk` como backend de cotacao

Arquivos principais:

- `opcoes/mt5_gateway.py`
- `opcoes/edge.py`
- `docs/edge-vps-runbook.md`

### Teste de estresse da API

Para medir throughput, latencia e taxa de erro da API live, use:

```bash
uv run python -m opcoes.stress_api --mode quote --symbol PETR4 --requests 200 --concurrency 20
```

Exemplos uteis:

```bash
uv run python -m opcoes.stress_api --mode health --base-url http://127.0.0.1:8011 --requests 300 --concurrency 30
uv run python -m opcoes.stress_api --mode metrics --base-url http://127.0.0.1:8011 --requests 120 --concurrency 12
uv run python -m opcoes.stress_api --mode batch --symbols PETR4,VALE3,ITUB4,BBAS3 --requests 150 --concurrency 15
uv run python -m opcoes.stress_api --mode search --query PETR --limit 10 --requests 100 --concurrency 10
uv run python -m opcoes.stress_api --mode quote --symbol PETR4 --requests 200 --concurrency 20 --json
```

Observacoes:

- o comando tenta reutilizar o token `app` de `OPCOES_EDGE_API_TOKENS`
- se preferir, informe `--token` ou configure `OPCOES_MARKET_DATA_TOKEN`
- o resumo mostra `req/s`, `p50`, `p95`, `p99`, codigos HTTP e erros mais frequentes
- para medir a stack completa em producao, aponte `--base-url` para o `opcoes-edge` publicado na VPS

## Deploy Docker no VPS

Fluxo recomendado para producao no VPS Linux:

- codigo versionado no GitHub
- aplicacao web em container Docker
- PostgreSQL rodando no host do VPS
- proxy HTTPS configurado depois, quando o dominio estiver pronto

Arquivos de deploy incluidos no repositorio:

- `Dockerfile`
- `compose.yaml`
- `.dockerignore`

### Variaveis para Docker no VPS

Ao usar `compose.yaml`, o container precisa enxergar o PostgreSQL do host.
No Linux, use `host.docker.internal` como host do banco dentro do `.env`:

```bash
DATABASE_URL=postgresql://opcoes_app:sua_senha_forte@host.docker.internal:5432/mercado_opcoes
OPCOES_PG_SCHEMA=admin
OPCOES_SECRET_KEY=troque-por-uma-chave-longa-e-unica
OPCOES_AUTH_SCHEMA=auth
OPCOES_AUTH_ENABLED=1
OPCOES_WEB_DEBUG=0
OPCOES_SESSION_COOKIE_SECURE=1
OPCOES_SESSION_COOKIE_SAMESITE=Lax
```

Observacao:

- use `OPCOES_SESSION_COOKIE_SECURE=0` enquanto estiver acessando por IP/HTTP
- troque para `1` quando colocar HTTPS com proxy reverso
- o login aplica rate limit por IP. Por padrão, cabeçalhos como `X-Forwarded-For` são ignorados; na VPS, `OPCOES_TRUST_PROXY_HOPS=1` declara o Caddy local como o único proxy confiável. Isso evita que um visitante escolha um IP falso para escapar do bloqueio.
- o rate limit agora fica persistido no schema de autenticacao (`OPCOES_AUTH_SCHEMA`), entao continua valendo mesmo com multiplos workers/instancias da web.
- ajustes opcionais:

```bash
OPCOES_LOGIN_MAX_ATTEMPTS=5
OPCOES_LOGIN_WINDOW_SECONDS=900
OPCOES_LOGIN_BLOCK_SECONDS=900
# Somente na VPS atrás do Caddy local:
OPCOES_TRUST_PROXY_HOPS=1
```

`OPCOES_LOGIN_MAX_ATTEMPTS=1` bloqueia já no primeiro erro; use esse valor
somente se esse comportamento mais rígido for desejado.

- formularios `POST` agora validam token CSRF. Se aparecer mensagem de formulario expirado, recarregue a pagina e envie novamente.
- snapshots, ranking, Fundamentus e configuracoes didaticas agora sao lidos da base compartilhada; posicoes, ledger, DARF e dados fiscais continuam isolados por usuario autenticado.

### Subir a aplicacao com Docker

Build e subida inicial:

```bash
docker compose build
docker compose up -d
```

Ver logs:

```bash
docker compose logs -f web
```

Checar banco de dentro do container:

```bash
docker compose exec web /app/.venv/bin/python -m opcoes.cli db check
```

Se o `db check` falhar com `host.docker.internal` em `timed out`, o PostgreSQL do host
normalmente ainda nao esta aceitando conexoes vindas da rede Docker. Corrija assim:

```bash
docker network inspect controle_de_opcoes_default --format '{{range .IPAM.Config}}{{.Subnet}}{{end}}'
sudo nano /etc/postgresql/16/main/postgresql.conf
```

No `postgresql.conf`, ajuste:

```bash
listen_addresses = '*'
```

Depois libere a sub-rede Docker no `pg_hba.conf`, trocando `<SUBNET_DOCKER>` pelo valor
retornado no `docker network inspect`:

```bash
echo "host    mercado_opcoes    opcoes_app    <SUBNET_DOCKER>    scram-sha-256" | sudo tee -a /etc/postgresql/16/main/pg_hba.conf
sudo ufw allow from <SUBNET_DOCKER> to any port 5432 proto tcp
sudo systemctl restart postgresql
docker compose exec web /app/.venv/bin/python -m opcoes.cli db check
```

Criar usuario inicial da aplicacao web:

```bash
docker compose exec web /app/.venv/bin/python -m opcoes.cli user create --username admin
```

Convidar um cliente com senha temporaria de primeiro acesso:

```bash
docker compose exec web /app/.venv/bin/python -m opcoes.cli user invite --username alice
```

Fluxo recomendado:

- o comando imprime uma senha temporaria forte uma unica vez no terminal
- voce copia `usuario + senha temporaria` e envia ao cliente por canal seguro
- no primeiro login, o sistema obriga o cliente a cadastrar a senha pessoal antes de acessar a plataforma
- depois da troca, a senha temporaria deixa de valer
- a senha temporaria expira em `3 horas`; se vencer, reemita com `user invite --replace`

Se quiser convidar e ja preparar o schema inicial do cliente no mesmo passo:

```bash
docker compose exec web /app/.venv/bin/python -m opcoes.cli user invite --username alice --bootstrap --from-schema admin
```

Preparar um segundo usuario sem copiar posicoes/DARF do `admin`:

```bash
docker compose exec web /app/.venv/bin/python -m opcoes.cli user bootstrap --username alice --from-schema admin
```

Observacoes:

- a base de mercado, relatorios indicados, Fundamentus e configuracoes didaticas agora e compartilhada por todos os usuarios.
- o schema do usuario continua reservado para posicoes, ledger, DARF, premios, exercicios e demais dados pessoais.
- o modo padrao `market` continua disponivel para compatibilidade operacional, sem misturar posicoes, ledger e DARF de outro usuario.
- se voce realmente quiser clonar tudo do schema base, use `--mode full`.
- cada usuario agora recebe um `app_schema` exclusivo e persistido no cadastro em `auth.web_users`, evitando colisao entre usernames como `ana.silva` e `ana_silva`.
- o schema de destino padrao do bootstrap usa esse `app_schema` exclusivo; se precisar, sobrescreva com `--target-schema`.
- depois de atualizar uma base antiga, rode `uv run python -m opcoes.cli user audit-schemas` para revisar o mapeamento e `uv run python -m opcoes.cli user migrate-schemas` para gravar/replicar os schemas legados de usuarios existentes.

Smoke test HTTP local no VPS:

```bash
curl http://127.0.0.1:8000/login
```

### Atualizar a aplicacao no VPS

Use preferencialmente o comando local `.\deploy\scripts\release.ps1` documentado em [Publicação a partir do computador pessoal](#publicação-a-partir-do-computador-pessoal). Ele valida Git e CI antes de chamar este script da VPS. O comando abaixo fica reservado para diagnóstico orientado, nunca como atalho de publicação:

```bash
cd ~/apps/controle_de_opcoes
bash deploy/scripts/update-vps.sh
```

Se quiser acompanhar a subida logo depois:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh logs -f web
```

### Migracao integral do PostgreSQL local para a VPS

Quando a origem local ja esta em PostgreSQL e voce quer levar **todas as tabelas da aplicacao**
para a VPS, use o fluxo abaixo. O comando faz copia **table-to-table via `COPY` streaming**,
preserva IDs/identidades e valida a contagem no final.

Tabelas migradas a partir dos schemas da aplicacao:

- `auth.web_users`
- `admin.settings`
- `admin.positions`
- `admin.ledger`
- `admin.darf_months`
- `admin.option_snapshots`
- `admin.underlying_snapshots`
- `admin.flow_history`
- `admin.iv_history`
- `admin.ranking_runs`
- `admin.ranking_entries`
- `admin.decisions`
- `admin.fundamentus_runs`
- `admin.fundamentus_snapshots`
- `admin.fundamentus_filter_runs`
- `admin.fundamentus_signals`
- `admin.ticker_metadata`
- `admin.service_runs`

Recomendacao operacional:

1. no VPS, pare momentaneamente a escrita da aplicacao:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh stop web
```

2. da sua maquina local, abra um tunel SSH para o PostgreSQL da VPS:

```bash
ssh -L 15432:127.0.0.1:5432 david@SEU_IP_DA_VPS
```

3. ainda na maquina local, com o `.env` apontando para o PostgreSQL de origem, rode:

```bash
uv run python -m opcoes.cli db migrate \
  --target-dsn postgresql://opcoes_app:SUA_SENHA_DA_VPS@127.0.0.1:15432/mercado_opcoes \
  --source-app-schema admin \
  --target-app-schema admin \
  --source-auth-schema auth \
  --target-auth-schema auth
```

Observacoes:

- por padrao, o destino sofre `TRUNCATE` antes da copia. Isso e o modo correto para migracao integral.
- use `--no-truncate` apenas em cenario muito controlado.
- para tabelas grandes como `option_snapshots` e `flow_history`, o processo pode levar algum tempo.

4. ao terminar, religue a aplicacao no VPS:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh up -d
```

5. valide a aplicacao:

```bash
deploy/scripts/opcoes-compose-vps.sh exec -T web /app/.venv/bin/python -m opcoes.cli db check
deploy/scripts/opcoes-compose-vps.sh exec -T web /app/.venv/bin/python -m opcoes.cli db optimize --username admin
deploy/scripts/opcoes-compose-vps.sh exec -T web /app/.venv/bin/python -m opcoes.cli user list
```

### Scraper com Docker

O mesmo container inclui Playwright + Chromium, entao o scraper pode rodar assim:

```bash
docker compose run --rm web uv run python -m opcoes.cli scrape
```

Se quiser exportar o snapshot atual:

```bash
docker compose run --rm web uv run python -m opcoes.cli snapshot export --output data/opcoes_latest.csv
```

### Compose para producao na VPS

O `compose.yaml` agora aceita tres variaveis para separar o ambiente de producao do ambiente local:

- `OPCOES_APP_ENV_FILE`: caminho do arquivo com segredos da app
- `OPCOES_WEB_BIND`: bind da porta HTTP interna da aplicacao
- `OPCOES_DATA_DIR`: pasta persistente do host para `data/`

Exemplo local:

```bash
docker compose up -d --build
```

Em produção, use o [fluxo oficial de publicação](#atualizar-a-aplicação).
Para diagnosticar o banco no container já publicado, use o helper versionado:

```bash
cd ~/apps/controle_de_opcoes
bash deploy/scripts/opcoes-compose-vps.sh exec -T web /app/.venv/bin/python -m opcoes.cli db check
```

Observacao:

- o helper `deploy/scripts/opcoes-compose-vps.sh` exporta `OPCOES_APP_ENV_FILE`, `OPCOES_WEB_BIND` e `OPCOES_EDGE_BIND`
- antes de chamar o Compose, ele le `OPCOES_WEB_BIND` e `OPCOES_EDGE_BIND` do arquivo apontado por `OPCOES_APP_ENV_FILE`
- isso permite fixar portas diferentes para `web` e `edge` diretamente no `/etc/controle_de_opcoes/app.env`
- em VPS com outra aplicacao ocupando `127.0.0.1:8001`, use por exemplo `OPCOES_EDGE_BIND=127.0.0.1:8011:8001`
- `update-vps.sh` também garante `OPCOES_TRUST_PROXY_HOPS=1` nesse arquivo sem mostrar, substituir ou versionar segredos; essa regra é necessária porque a web é publicada apenas via Caddy em `127.0.0.1:8000`.

### Agendamento do scraper na VPS com systemd

Arquivos versionados:

- `deploy/scripts/run_scrape_cycle.sh`
- `deploy/scripts/check_scrape_watchdog.sh`
- `deploy/systemd/opcoes-scrape.service`
- `deploy/systemd/opcoes-scrape.timer`
- `deploy/systemd/opcoes-scrape-watchdog.service`
- `deploy/systemd/opcoes-scrape-watchdog.timer`

O script faz este ciclo:

1. valida o banco com `db check`
2. executa `scrape --statusinvest`
3. exporta o snapshot consolidado para `data/opcoes_latest.csv`
4. executa `fundamentus`
5. executa `fundamentus-filter`
6. aplica `retention` para remover somente dados de mercado de opções vencidas há mais de três meses-calendário

## Runbook Rápido da VPS

Para manutenção remota, use o alias SSH `hostinger-opcoes` configurado no
computador de operação. O [diagnóstico PostgreSQL](#compose-para-producao-na-vps)
roda pelo container web com a configuração de produção já carregada.

### Atualizar o sistema operacional e o kernel

Manutenção do Ubuntu é separada do deploy da aplicação. Confira primeiro a
distribuição (`cat /etc/os-release`), o kernel em execução (`uname -r`), o aviso
oficial da vulnerabilidade, espaço em `/boot`, integridade de pacotes e saúde dos
serviços. Atualizar outros pacotes ou reiniciar não comprova correção do kernel.

Na VPS Ubuntu, atualize os índices e revise a simulação antes de instalar:

```bash
sudo apt-get update
sudo apt-get -s --with-new-pkgs upgrade
sudo apt-mark showhold
sudo dpkg --audit
```

Após revisar os pacotes e prever a indisponibilidade da manutenção:

```bash
sudo apt-get --with-new-pkgs upgrade
sudo apt-get check
sudo systemctl reboot
```

`--with-new-pkgs` permite dependências novas, como `apt upgrade`, sem remover
pacotes. Preserve configurações existentes e bloqueios de pacotes; não force
`unhold`, `dist-upgrade`, kernels externos ou `autoremove` como atalho.

Para uma correção exclusiva do kernel `linux-virtual`, consulte o aviso oficial,
confira a origem e a versão candidata e simule a atualização direcionada:

```bash
sudo apt-cache policy linux-virtual linux-image-virtual
sudo apt-get -s install --only-upgrade linux-virtual
```

Após revisar a versão corrigida e as dependências, instale preservando as
configurações existentes:

```bash
sudo apt-get --no-remove \
  -o Dpkg::Options::=--force-confdef \
  -o Dpkg::Options::=--force-confold \
  install --only-upgrade linux-virtual
```

Antes de um reinício, confirme que Docker, Caddy e PostgreSQL estão habilitados
e que os containers da aplicação têm política de retorno automático.

Depois da reconexão, valide `uname -r`, `systemctl --failed`, PostgreSQL,
containers, `/login` e `/health` locais e públicos. Para certificar uma correção,
compare o pacote efetivamente em execução com o aviso de segurança da
distribuição; `needrestart` informar kernel atualizado significa apenas que não
há outro kernel instalado pendente de ativação.

Registro da manutenção de 01/11/2026, atualização direcionada para
`6.8.0-149-generic` em 06/11/2026 e confirmação final da correção da
CVE-2026-98432 pelo registro de segurança Ubuntu em 11/11/2026:
[relatório da VPS](docs/manutencao-vps-2026-11-01.md).

### Atualizar a aplicação

A forma recomendada é um comando único no computador pessoal:

```powershell
.\deploy\scripts\release.ps1
```

Ele só chama o atualizador oficial da VPS após a validação local e do CI. O atualizador remoto continua sendo:

```bash
cd ~/apps/controle_de_opcoes
bash deploy/scripts/update-vps.sh
```

O script:

- falha cedo se a worktree estiver suja
- roda `git fetch` + `git pull --ff-only`
- recusa iniciar o build quando o diretório do Docker tem menos de `5GB` livres por padrão (`DOCKER_MIN_FREE_KB=5242880`)
- rebuilda a stack Docker
- reaproveita a camada de dependências e do Chromium quando somente o código ou o README mudam
- espera `web` e `edge` responderem antes de concluir
- valida `web` e `edge`
- reinicia uma única vez quando o próprio script foi atualizado pelo `git pull`, para aplicar a nova regra antes do rebuild
- remove somente imagens antigas, sem uso e rotuladas como pertencentes ao projeto `controle_de_opcoes`; imagens ativas, imagens de outros projetos, containers, volumes e dados persistentes são preservados
- reserva automaticamente `2GB` para cache Docker de build e remove o excedente não utilizado; ajuste somente se necessário com `DOCKER_BUILD_CACHE_RESERVED_SPACE`
- exibe `docker system df` ao final para deixar o consumo de espaço registrado no log do deploy

Importante:

- `git pull` sozinho nao e suficiente, porque ele nao rebuilda os containers nem faz smoke test
- `release.ps1` deve ser usado no computador pessoal para impedir que um commit sem CI verde chegue à VPS; ele não usa `docker compose` localmente
- usamos `bash deploy/scripts/update-vps.sh` em vez de executar o arquivo diretamente para nao depender do bit de execucao preservado apos `git pull` feito a partir de ambientes Windows

Se o Ranking diário exibir um erro de carregamento, use **Tentar novamente**.
Se persistir, consulte os logs do container `web` para a rota `/partial/ranking`.
O ranking aceita campos numéricos vazios no snapshot e ordena métricas ausentes
ao fim do desempate.

Se a VPS estiver com arquivos locais divergentes, o script deve parar. Consulte primeiro:

```bash
cd ~/apps/controle_de_opcoes
git status --short
git diff
```

Não use `git checkout`, `safe.directory`, mudança de proprietário ou permissões como atalho. Identifique a origem da divergência, faça a correção no repositório local, revise, teste, versione e publique; depois execute novamente o script oficial.

### Subir e parar a stack

Subir sem rebuild:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh up -d
```

Subir com rebuild:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh up -d --build
```

Parar:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh down
```

### Logs e status

Containers e portas:

```bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

Logs da web:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh logs -f web
```

Logs do edge:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh logs -f edge
```

### Testes rápidos

Web:

```bash
curl -i http://127.0.0.1:8000/login
```

Edge:

```bash
curl -i http://127.0.0.1:8011/health
```

 Gateway privado pela tailnet:

```bash
curl -i http://100.70.177.96:8000/health
curl -i http://100.70.177.96:8000/ready
curl -i http://100.70.177.96:8000/internal/v1/metrics
```

Quote via edge com bearer token:

```bash
TOKEN=$(sudo sed -n 's/^OPCOES_EDGE_API_TOKENS=app=//p' /etc/controle_de_opcoes/app.env)
curl -i -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8011/v1/quotes/PETR4
```

### Variáveis principais

Arquivo principal de produção:

```bash
/etc/controle_de_opcoes/app.env
```

Valores importantes no ambiente atual:

```env
MT5_GATEWAY_BASE_URL=http://100.70.177.96:8000
OPCOES_WEB_BIND=127.0.0.1:8000:8000
OPCOES_EDGE_BIND=127.0.0.1:8011:8001
```

O helper `deploy/scripts/opcoes-compose-vps.sh` lê `OPCOES_WEB_BIND` e `OPCOES_EDGE_BIND` diretamente desse arquivo antes de chamar o Docker Compose.

### Diagnóstico rápido

Se o edge não subir:

```bash
sudo ss -ltnp | grep :8011
```

Se o gateway MT5 parar de responder:

```bash
tailscale status
curl -i http://100.70.177.96:8000/health
```

Painel web:

- a aba `Configuracoes` passa a mostrar o status do ciclo agendado, com ultima execucao, inicio, fim, duracao e proxima execucao prevista.
- as marcacoes usam a tabela `service_runs`, gravada automaticamente pelo proprio job agendado.
- se uma execucao ficar tempo demais sem finalizar, o painel sinaliza `Possivel travamento`.
- um watchdog do host reconcilia execucoes que morrerem fora do fluxo normal e evita deixar o painel preso em `Em andamento`.

Observacoes importantes:

- o timer atualiza dados; ele nao sobe `opcoes.web`, porque a aplicacao web ja fica publicada continuamente via `docker compose up -d`.
- o fluxo da VPS nao usa `--headful` nem o proxy legado da maquina antiga.
- o CSV exportado diariamente pode ser usado para download/conferencia operacional.

Instalacao no VPS:

```bash
cd ~/apps/controle_de_opcoes
sudo mkdir -p /etc/controle_de_opcoes
sudo cp deploy/env/app.env.example /etc/controle_de_opcoes/app.env
sudo chown root:david /etc/controle_de_opcoes/app.env
sudo chmod 640 /etc/controle_de_opcoes/app.env
chmod +x deploy/scripts/opcoes-compose-vps.sh
chmod +x deploy/scripts/run_scrape_cycle.sh
chmod +x deploy/scripts/check_scrape_watchdog.sh
sudo cp deploy/systemd/opcoes-scrape.service /etc/systemd/system/
sudo cp deploy/systemd/opcoes-scrape.timer /etc/systemd/system/
sudo cp deploy/systemd/opcoes-scrape-watchdog.service /etc/systemd/system/
sudo cp deploy/systemd/opcoes-scrape-watchdog.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now opcoes-scrape.timer
sudo systemctl enable --now opcoes-scrape-watchdog.timer
sudo systemctl list-timers opcoes-scrape.timer
sudo systemctl list-timers opcoes-scrape-watchdog.timer
```

Antes de subir a aplicacao, edite `/etc/controle_de_opcoes/app.env` e troque todos os placeholders de senha/chave.

O unit `opcoes-scrape.service` chama o script via `/bin/bash`, entao o agendamento nao depende do bit de execucao continuar preservado apos `git pull` feito em ambientes Windows.
O helper `deploy/scripts/opcoes-compose-vps.sh` centraliza o uso de `/etc/controle_de_opcoes/app.env`, bind local `127.0.0.1:8000:8000` e a pasta persistente `/home/david/apps/controle_de_opcoes/data`.

Logs da ultima execucao:

```bash
sudo journalctl -u opcoes-scrape.service -n 200 --no-pager
sudo journalctl -u opcoes-scrape-watchdog.service -n 50 --no-pager
```

Consulta rapida das execucoes registradas no banco:

```bash
deploy/scripts/opcoes-compose-vps.sh exec -T web /app/.venv/bin/python -m opcoes.cli service-run list
```

Para atualizar o mercado manualmente na VPS, inicie o mesmo serviço do timer.
O painel `Configurações > Automação e serviços` mostra o andamento.

```bash
sudo systemctl start opcoes-scrape.service
```

Para executar pontualmente a verificação do watchdog:

```bash
sudo systemctl start opcoes-scrape-watchdog.service
```

Diagnostico rapido para distinguir rodando de travado:

```bash
sudo systemctl status opcoes-scrape.service
sudo systemctl show opcoes-scrape.service -p ActiveState -p SubState -p Result
sudo journalctl -u opcoes-scrape.service -f
```

### Como validar se o scrape esta funcionando

Checklist operacional rapido:

1. confirme se o job esta ativo no `systemd`:

```bash
sudo systemctl status opcoes-scrape.service --no-pager
```

Leitura esperada:

- `Active: activating (start)` ou `active` enquanto o ciclo ainda estiver em execucao
- `Active: inactive (dead)` logo depois que terminar com sucesso
- se houver `failed`, investigue o `journalctl`

2. confirme se o log continua avancando:

```bash
sudo journalctl -u opcoes-scrape.service -f
```

Leitura esperada:

- novas linhas com etapas como `Rodando scrape`, `Exportando snapshot CSV`, `Atualizando Fundamentus` e `Ciclo concluido`
- mensagens repetidas de download e `OK (...)` tambem indicam progresso real
- se o log parar por muito tempo no mesmo ponto, vale investigar possivel travamento

3. confira o timer do agendamento:

```bash
sudo systemctl status opcoes-scrape.timer --no-pager
```

Leitura esperada:

- o `.service` pode aparecer como `disabled` sem problema
- quem precisa estar habilitado e ativo e o `opcoes-scrape.timer`

4. confira o reflexo no painel web:

- em `Configuracoes > Automacao e servicos`, o status deve mudar de `Em andamento` para `Concluido` ao final
- `Ultimo fim`, `Duracao` e `Resumo` devem ser preenchidos quando o ciclo terminar

5. se quiser confirmar pelo banco da aplicacao:

```bash
cd ~/apps/controle_de_opcoes
deploy/scripts/opcoes-compose-vps.sh exec -T web /app/.venv/bin/python -m opcoes.cli service-run list
```

Leitura esperada:

- a execucao atual aparece como `running` enquanto roda
- ao final, deve virar `success`
- se morrer fora do fluxo normal, o watchdog pode marcar como `failed`
- confira no log e nas telas a data dos snapshots de opções e da Fundamentus e investigue avisos de falha por ativo. O status `success` indica que o script terminou, mesmo quando a fonte de mercado deixou lacunas.

Observacao de horario:

- o timer versionado roda em `Mon..Fri *-*-* 05:00:00 UTC`, que equivale a `02:00` em `America/Sao_Paulo` no cenario atual.
- esse horario foi antecipado para evitar sobreposicao com o `apt-daily-upgrade`, que reinicia o PostgreSQL na janela da manha.
- se voce mudar a politica de horario depois, ajuste o `OnCalendar` e rode `sudo systemctl daemon-reload`.
- para publicar mudanças de código, use o [fluxo oficial de publicação](#atualizar-a-aplicação).
- na tela de configuracoes, o painel de automacao separa `Ultimo horario previsto` de `Ultimo inicio real`, evitando confundir o horario agendado do servico com um disparo manual ou atrasado.
- timestamps de cotacao agora sao exibidos para o usuario em `America/Sao_Paulo`, enquanto o timestamp bruto do provider continua visivel para auditoria.

## Usuários (acesso web)

```bash
uv run python -m opcoes.cli user create --username admin
uv run python -m opcoes.cli user list
uv run python -m opcoes.cli user invite --username alice --bootstrap --from-schema admin
uv run python -m opcoes.cli user bootstrap --username alice --from-schema admin
uv run python -m opcoes.cli user audit-schemas
uv run python -m opcoes.cli user migrate-schemas
```

Use `user invite` para emitir senha temporaria e `user bootstrap` quando quiser criar o acesso e preparar o schema inicial do cliente na mesma operacao. O schema de destino padrao agora segue o `app_schema` exclusivo gravado para cada usuario.

## Variáveis de ambiente relevantes

- `DATABASE_URL`
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DB_HOST`, `DB_PORT`
- `OPCOES_PG_SCHEMA`
- `OPCOES_SHARED_SCHEMA`
- `OPCOES_AUTH_SCHEMA` (schema da autenticação web; default: `auth`)
- `OPCOES_SECRET_KEY`
- `OPCOES_AUTH_ENABLED`
- `OPCOES_TEMP_PASSWORD_TTL_SECONDS`
- `OPCOES_ADMIN_USER`
- `OPCOES_ADMIN_PASSWORD`
- `OPCOES_ADMIN_REPLACE_PASSWORD`
- `OPCOES_WEB_DEBUG`
- `OPCOES_SESSION_IDLE_MINUTES`
- `OPCOES_SESSION_COOKIE_SECURE`
- `OPCOES_SESSION_COOKIE_SAMESITE`
- `OPCOES_LOGIN_MAX_ATTEMPTS`
- `OPCOES_LOGIN_WINDOW_SECONDS`
- `OPCOES_LOGIN_BLOCK_SECONDS`
- `OPCOES_RANKING_CACHE_SECONDS`
- `OPCOES_PERF_TIMING_ENABLED`
- `OPCOES_WEB_WORKERS`
- `OPCOES_WEB_WORKER_CLASS`
- `OPCOES_WEB_THREADS`
- `OPCOES_WEB_TIMEOUT_SECONDS`

## Testes

```bash
uv run pytest -q
```

Observação: testes marcados com `requires_postgres` são pulados automaticamente quando não há `DATABASE_URL`/`POSTGRES_*` configurado.
Artefatos locais de apoio, como `.agents/` e diretórios temporários de teste, não fazem parte do versionamento padrão do projeto.

E2E opcional:

```bash
RUN_E2E_TESTS=1 uv run pytest tests/test_scraper_e2e.py
```

## Melhorias recentes

Plano e critérios de aceitação da estabilização: [docs/plano-estabilizacao-auditoria.md](docs/plano-estabilizacao-auditoria.md). Esta primeira etapa não executa reparo financeiro histórico nem migração em lote.

Diagnóstico funcional da operação, linha de base da produção e ordem das próximas entregas: [docs/diagnostico-funcional-operacao.md](docs/diagnostico-funcional-operacao.md). Ele separa lacunas históricas sem evidência de falhas de cadastro novas e proíbe recriação por estimativa.

A suíte PostgreSQL exige agora que a repetição de cadastro de opção, movimentação manual, expiração, exercício de PUT e exercício de CALL gere apenas um efeito financeiro e um recibo de operação. Esses testes usam banco descartável; nunca criam registro de teste na base real.

- `Desempenho` agora separa contrato, garantia, vínculo de estoque, resultado e custos compartilhados; preencher um estado não reabre nem reclassifica os demais.
- custos de nota sem rateio deixam de ser alerta vermelho e pendência do usuário: são agrupados por referência exata, sem certificar automaticamente o lançamento no caixa. A conciliação de DARF e líquidos dependentes fica explicitamente não verificável enquanto faltar a base individual.
- `Cash-Covered Put` deriva automaticamente o capital de garantia como `strike × quantidade`, inclusive no histórico quando o capital persistido estiver ausente ou inválido.
- atualizações na grade genérica de `Posições` agora são transacionais e só ressincronizam o ledger quando um campo financeiro realmente muda; editar apenas observações não altera resultado ou caixa.
- `Cash-Covered Put` agora tem guarda isolada de estrategia: bloqueia cadastro/edicao com ticker que nao seja PUT, data invalida, posicao nao vendida, ativo-base ausente, fechamento sem motivo e recompra/exercicio incoerentes.
- ao cadastrar `cash_put`, a aplicacao registra premio e provisao DARF automaticamente, mesmo que o usuario esqueca o checkbox, evitando posicao sem ledger financeiro.
- o cadastro de `cash_put` agora e atomico: se falhar qualquer lancamento financeiro obrigatorio, a posicao tambem nao fica gravada pela metade.
- a aba `Cash-Covered Put` passa a se denunciar quando encontrar dados legados divergentes, como premio, recompra, exercicio ou resultado realizado fora do esperado.
- `Covered Call` agora tem guarda isolada de estrategia: bloqueia ativo-base incoerente com o ticker da CALL, data invalida, duplicidade provavel, vencimento/exercicio sem data confirmada e fechamento incoerente.
- a aba `Covered Call` passa a se denunciar quando encontrar premio, recompra, exercicio, baixa de estoque, resultado realizado, duplicidade ou lote legado aberto divergente.
- `Aposta / Ranking` agora registra automaticamente o `BUY` de entrada para opcao comprada e ressincroniza esse lançamento ao editar preço, quantidade ou taxa, sem duplicar caixa.
- em opcao comprada ja encerrada, o `BUY` de entrada fica separado dos custos de fechamento; as taxas de venda continuam abatendo o resultado realizado, evitando falso alerta em operacoes como compra e venda posterior da mesma CALL.
- a aba `Ranking` agora mostra um quadro de lucros e prejuizos para compras de CALL/PUT: resultado realizado, lucros, prejuizos, capital ainda em risco nas opcoes abertas e ultimas operacoes por tipo.
- a aba `Ranking` passa a se denunciar quando uma opcao comprada nao tem compra registrada no ledger ou quando o cadastro deixa de parecer uma opcao comprada valida.
- a aba `Posicoes` agora tem guarda transversal isolada em `opcoes/positions_guard.py`: denuncia data invalida, status incoerente, posicao aberta com campos de saida, posicao fechada sem data/motivo/preco e divergencias herdadas dos guards das estrategias.
- a excecao para posicao de estoque fechada sem preco e restrita a consolidacao tecnica documentada de `Covered Call`, quando outra CALL exercida do mesmo ativo/data ja registrou o SELL economico no ledger. Sem essa prova, o sistema pede nota/preco e nao presume o resultado.
- a aba `Auditoria` agora usa reconciliacao isolada em `opcoes/audit_reconciliation.py`: confere premio, DARF, recompra, compra de opcao comprada, ASSIGN de PUT, SELL de CALL exercida e resultado realizado sem misturar significados.
- em PUT exercida antiga, a `Auditoria` aceita lote legado como prova do exercicio somente quando a posicao de estoque tem `parent_position_id` apontando para a PUT; sem esse vinculo, o sistema denuncia a falta de evento `PUT_ASSIGNMENT`.
- divergencias da `Auditoria` passam a aparecer como alertas de regra no topo da tela, em vez de ficarem apenas como numeros vermelhos na tabela larga.
- higiene de repositório reforçada para ignorar artefatos locais de `.agents/` e temporários de teste, evitando ruído no Git e no VS Code.
- autenticacao web agora fica em schema dedicado de auth, com provisionamento via `user invite`/`user bootstrap`, `auth.web_users` incluido no `db migrate` e TTL configuravel para senha temporaria.
- README agora documenta `db optimize` para criar os indices recomendados apos bootstrap ou migracao.
- README detalha melhor o rate limit de login por IP, incluindo a dependencia de `ProxyFix` e a persistencia no schema de autenticacao.
- deploy base para VPS com `Dockerfile`, `compose.yaml` e `.dockerignore`.
- README agora documenta fluxo de deploy Docker usando PostgreSQL no host do VPS.
- README agora consolida um bloco unico de atualizacao rapida da VPS com `git pull origin main`, rebuild, teto para cache Docker nao utilizado e `db check`.
- o deploy versionado da VPS agora executa o build antes de parar a stack e recria os containers somente com imagens prontas. Isso evita queda em falha de build e o conflito de nomes fixos do Docker Compose durante a troca.
- painel de `Configuracoes` agora sinaliza `Possivel travamento` quando um ciclo fica tempo demais sem finalizar, e o host passa a ter um watchdog para reconciliar status `running` orfao.
- web app endurecida com exigencia de `OPCOES_SECRET_KEY` segura em producao, CSRF em formularios, headers HTTP de seguranca e rate limit no login.
- CLI `db migrate` agora faz migracao integral entre PostgreSQLs com bootstrap do destino, `COPY` streaming e validacao de contagem.
- assets versionados de `systemd` agora permitem agendar o ciclo de scrape/fundamentus diretamente na VPS, incluindo export diario de `data/opcoes_latest.csv` as 02:00 de `America/Sao_Paulo`.
- CLI `retention` agora aplica politica automatica de expiracao para snapshots e historicos de mercado, preservando dados do usuario, auditoria e DARF.
- aba `Configuracoes` agora inclui um painel de automacao com historico do job agendado, inicio, fim, duracao, status e proxima execucao prevista.
- CLI `service-run` registra e lista execucoes do ciclo agendado para alimentar esse painel.

- Runtime consolidado em PostgreSQL, sem fallback operacional.
- `snapshot export` usa o backend ativo da aplicação.
- backfill pós-scrape grava no mesmo backend principal.
- checkpoint do scraper migrado para arquivo JSON local de retomada.
- históricos auxiliares do scraper (`iv_history` e `flow_history`) migrados para tabelas no PostgreSQL.
- histórico de ranking/decisões (`history`) e apuração fiscal (`tax`) migrados para fluxo PostgreSQL.
- comandos e módulos legados de migração/backup SQLite removidos da CLI.
- mensagens de execução atualizadas para deixar claro onde os dados são persistidos.
- autenticação web migrada para PostgreSQL (`auth.web_users`).
- runtime sem suporte a `db_path`/`OPCOES_DB_PATH` e sem diretórios de usuário por arquivo (`OPCOES_USERS_DB_DIR`).
- testes legados acoplados a SQLite removidos/ajustados; integração de banco agora usa marcador `requires_postgres`.

- cadastro web de `covered_call`/`cash_put` agora normaliza a perna da opcao como `Vendida` no backend e reforca a orientacao do formulario para evitar registro incoerente.
- painel de `covered_call` agora usa o ativo-base normalizado dos lotes em estoque, evitando sumir cobertura quando o ticker da acao foi digitado errado mas o `underlying` esta correto.
- fluxo de `covered_call` agora usa estoque consolidado por ativo como referencia operacional, sem depender do `lote pai` para validar garantia.
- shell cache de `covered_call` agora invalida depois de atualizar estoque consolidado, os filtros voltaram a persistir entre visitas e o parsing do ranking shell foi consolidado para evitar drift entre a home e o dashboard parcial.
- painel de `Automacao e servicos` agora destaca o horario previsto em `America/Sao_Paulo` separado do inicio real da execucao, corrigindo a leitura do horario de inicio do ciclo agendado.
- fluxo de PUT exercida agora destaca, na tela de `cash-covered-put`, o debito do exercicio, a atualizacao do estoque consolidado e os proximos passos de conferencia.
- exercicio de CALL agora baixa o estoque consolidado automaticamente e preserva historico fechado para auditoria fiscal.
- inferencia de ticker agora nao confunde acoes como `BBAS3` com opcoes, evitando que lotes em estoque aparecam indevidamente na lista de `Cash-Covered Put`.
- auditoria agora inclui o impacto de `ASSIGN` no caixa, reconcilia o lote criado no exercicio da PUT e mostra o liquido total da operacao incluindo exercicio.
- reparos historicos de exercicio de CALL agora usam um comando versionado, com simulacao obrigatoria por padrao e validacao de CALL, historico de acao, evento de estoque e SELL antes de qualquer escrita. Para um caso confirmado pela nota, rode primeiro `uv run python -m opcoes.cli repair covered-call-exercise-fee --call-position-id <id-call> --stock-position-id <id-acao> --sale-fees <valor>`; somente depois de conferir o resultado use a mesma linha com `--apply`. O comando so atualiza o valor do SELL e a taxa do evento `CALL_EXERCISE`; nao altera quantidade, preco, premio, DARF ou resultado fiscal da acao.
- reparos documentais de PUT exercida usam `uv run python -m opcoes.cli repair cash-put-exercise --put-position-id <id> --exercise-date YYYY-MM-DD --original-strike <valor> --exercise-strike <valor> --purchase-fees <valor> --source-ref "<notas>"`. Sem `--apply`, o comando apenas simula e valida posição, ASSIGN, REALIZED, evento e a cadeia de estoque. Ao aplicar, ele corrige somente a posição auditada: data do exercício, débito líquido, custos do estoque, strike original e strike aplicado. Declarações posteriores de estoque preservam seu saldo e PM final; só as referências históricas "antes" são reatualizadas.
- Para exercícios integrais de PUTs vendidas da mesma nota, com despesa compartilhada, use `uv run python -m opcoes.cli repair cash-put-assignment-note --broker <corretora> --note-number <número> --exercise-date YYYY-MM-DD --settlement-date YYYY-MM-DD --leg ID:TICKER:QTD:STRIKE --leg ID:TICKER:QTD:STRIKE --shared-fees <valor> --net-debit <valor>`. Confira a prévia antes de repetir com `--apply`. A operação baixa as opções, dá entrada nas ações na data do exercício e registra o débito e a despesa única na liquidação. O PM fica em revisão enquanto a despesa estiver sem rateio. O recibo impede a reaplicação da nota.
- Para registrar a venda integral documentada de opção comprada da estratégia Ranking, use `uv run python -m opcoes.cli repair option-sale-note --help`. Informe posição, ticker, quantidade vendida, pregão, liquidação, referência da nota, preço, despesa individual e líquido. Quando a quantidade divergir da abertura, informe também a data do ajuste contratual. Confira a prévia antes de repetir com `--apply`. A baixa preserva o débito de compra, grava o crédito na liquidação e expõe a referência da nota na aba Posições.
- ajustes por provento têm campos próprios para o strike da abertura, o strike ajustado e a data do ajuste. Use `uv run python -m opcoes.cli repair contract-adjustment --position-id <id> --original-strike <valor> --adjusted-strike <valor> --adjustment-date YYYY-MM-DD --source-ref "<fontes>"` primeiro sem `--apply`. Esse reparo não muda prêmio, resultado, DARF, garantia, vínculo de estoque ou taxas compartilhadas; ele apenas preserva a cronologia documental do contrato.
- em `Desempenho`, um contrato com ajuste auditado mostra o strike ajustado e sua data ao lado da fonte, sem alterar o strike original usado como base histórica da estratégia.
- despesas de nota compartilhada agora usam o tipo de ledger `SHARED_NOTE_FEE` e marcam as posições envolvidas como pendentes de rateio documental; o custo afeta o caixa uma única vez, mas não é inventado como resultado individual de Cash-Covered Put ou Covered Call.
- no cadastro de posição, marque `A nota tem despesas compartilhadas sem rateio por operação` e informe a referência exata da nota. Nesse caso, deixe `Taxas` vazias ou em zero: a aplicação não estima custo individual e identifica o resultado como anterior ao custo compartilhado. A marcação não lança a despesa no caixa; confira o total da nota e registre-o uma única vez por fluxo auditável antes de considerar o saldo conciliado.
- em `Cash-Covered Put` > `Movimentar Caixa`, o tipo `Despesa compartilhada de nota` recebe o valor **positivo** total e a referência obrigatória; grava um débito único `SHARED_NOTE_FEE`. Antes de salvar, confira se a referência ainda não existe nas movimentações, pois um segundo formulário novo representa uma nova despesa.
- artefatos Python compilados (`__pycache__` e `*.pyc`) deixaram de ser versionados, evitando ruido local no `git status`.
- README agora documenta o cadastro manual de venda de opcao a partir da nota de corretagem e a conferencia posterior na auditoria.
- tela de `positions` agora traz um painel didatico de resultados realizados por ano e por mes, com lista das baixas do periodo e isolamento por usuario autenticado.
- painel de `positions` agora separa resultado bruto, taxas e resultado fiscal liquido, alinhando a visao do usuario com o `Resultado mes` da DARF.
- rota `/positions` agora tem teste de regressao para garantir que o template sempre receba `realized_summary` e nao quebre em tempo de execucao.
- baixa/parcial da posicao agora sincroniza `resultado realizado` no ledger para auditoria fiscal.
- sincronizacao de baixa entre `positions` e `ledger` foi ajustada para nao falhar por wrapper de conexao cruzado entre modulos.
- auditoria agora separa `caixa` de `resultado realizado`, evitando misturar fluxo financeiro com lucro/prejuizo tributavel.
- DARF agora usa apuracao mensal com compensacao de prejuizo e IRRF, mantendo a provisao de caixa apenas como apoio didatico.
- CLI `tax` agora mostra base tributavel, prejuizo acumulado e DARF liquida do mes.

## Troubleshooting Playwright (uv)

Se `uv run playwright install chromium` falhar com 404 em URL `chrome-for-testing-public/...`:

```bash
uv run playwright --version
uv add "playwright==1.57.0"
uv run playwright install chromium
```

Smoke test rapido:

```bash
uv run python -c "from playwright.sync_api import sync_playwright; p=sync_playwright().start(); b=p.chromium.launch(headless=True); page=b.new_page(); page.goto('https://example.com'); print(page.title()); b.close(); p.stop()"
```

## Retencao automatica

Comando principal:

```bash
uv run python -m opcoes.cli retention
uv run python -m opcoes.cli retention --dry-run
```

Política padrão por tabela:

- `positions`, `ledger`, `darf_months`, `settings`, `web_users`, `decisions`, `ticker_metadata` e `service_runs`: preservados para sempre.
- `option_snapshots`: preservados até três meses-calendário após o vencimento. Sem vencimento válido, não são apagados automaticamente.
- `underlying_snapshots`: 400 dias para suportar HV longa (ate 252 dias com folga).
- `iv_history`: preservado até três meses-calendário após o vencimento. Sem vencimento válido, não é apagado automaticamente.
- `flow_history`: 60 dias.
- `ranking_entries` e `ranking_runs`: 60 dias.
- `fundamentus_*`: 365 dias.

Observacoes:

- a retenção limpa apenas dados de mercado e apoio operacional; não toca nos dados fiscais nem nas operações do usuário.
- o plano de evolução para registros permanentes, correção rastreável e cadastro seguro está em `docs/plano-registro-permanente.md`.
- a conferência dos cadastros de setembro, incluindo a KLBNJ196 (#73) validada em 02/10/2026, está em [docs/conferencia-setembro-2026.md](docs/conferencia-setembro-2026.md); confira a produção antes de repetir qualquer lançamento.
- a [execução de 05/10 da auditoria de setembro](docs/auditoria-setembro-2026.md#execução-em-05102026--registros-sincronizados-após-autorização) confirmou a baixa da KLBNJ196 e a representação das dez execuções das quatro notas. Custos compartilhados, origem dos depósitos e conciliação fiscal ainda exigem conferência.
- a [auditoria operacional de outubro](docs/auditoria-outubro-2026.md), executada em 22/10/2026, documenta cinco baixas, quatro aberturas, despesas de notas sem rateio, atualização do estoque vendido e acréscimo de garantia declarado. A verificação terminou sem alertas nas regras atuais; apuração fiscal das vendas à vista e separação entre garantia em investimentos e caixa permanecem pendentes. Os registros foram feitos na aplicação publicada, sem mudança de código ou necessidade de deploy.
- a retomada do fechamento de outubro em 01/11/2026, no mesmo relatório, conciliou sete notas e registrou VALEJ693 (#82) e KLBNK196 (#83), com recibos e ledger conferidos. Pelo PM cadastrado e declarado pelo usuário, as três vendas de ações resultam em R$ 2.543,46 após a despesa conjunta; a tela fiscal ainda não inclui essas vendas e o imposto zero exibido não certifica o mês. O quadro operacional ficou em R$ 111.984,66 totais, R$ 92.922,00 reservados e R$ 19.062,66 disponíveis. Não houve duplicação da garantia, reparo fiscal ou deploy; os registros já estão na base publicada.
- em `Posições`, a baixa total de opção vendida distingue **taxas da entrada** de **taxas da recompra**. Preencha o preço real da recompra, sua data e o motivo `Recompra para encerrar`; informe apenas os custos individuais dessa recompra no novo campo. O débito inclui esses custos e o resultado realizado desconta entrada + recompra; prêmio recebido e provisão original não são reescritos. Não repetir custos compartilhados já lançados. Campos antigos preservam a taxa de recompra existente; reabrir exige zerá-la explicitamente. O schema adiciona `buyback_fees` com padrão zero pelo mecanismo versionado existente, sem alterar valores históricos.
- alterações e anulações de `positions` e `ledger` preservam o estado anterior em `record_history`; a interface exige motivo ao anular um registro.
- o histórico da posição exibe separadamente as alterações de `Taxas da recompra`, para permitir conferir o custo da baixa sem confundi-lo com a entrada.
- após uma atualização que inclua o histórico, instale-o uma vez no schema ativo: `uv run python -m opcoes.cli db history-install`.
- o cadastro de posição/opção, movimentação manual de caixa, exercício e expiração usam um recibo único por envio: repetir o mesmo formulário não cria outro registro. Após uma atualização, instale a estrutura uma vez no schema ativo: `uv run python -m opcoes.cli db receipts-install`.
- estorno de movimentação manual preserva o lançamento original e cria outro, de sinal contrário, vinculado a ele. Lançamentos de estratégia e posições com efeitos financeiros não podem ser anulados isoladamente.
- a edição direta também é limitada a movimentação manual sem estorno e exige motivo; a versão anterior fica no histórico imutável.
- o script `deploy/scripts/run_scrape_cycle.sh` agora aplica essa retencao ao final do ciclo agendado.
