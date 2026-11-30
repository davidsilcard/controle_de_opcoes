# Estado operacional

Última revisão em 30/11/2026. Horários em `America/Sao_Paulo`. Atualize este
arquivo quando houver evidência nova ou uma decisão que mude o próximo passo.

## Verificado nesta retomada

| Área | Evidência |
| --- | --- |
| Repositório | Use `main` e confira checkout e referência remota na retomada. A entrega das baixas de novembro está registrada em `15aa9fb`, após o release `fa4eff4`. |
| VPS | Release `4251618` concluído em 28/11 pelo fluxo oficial após aprovação do CI PostgreSQL. O script confirmou o SHA, `/login` local e `/health` da Edge. Em 30/11, o checkout da VPS continuava no mesmo SHA, com `/login` local em HTTP 200 e teste PostgreSQL positivo. |
| PostgreSQL | Pelo alias `hostinger-opcoes`, o `db check` no container web confirmou conexão TCP e execução de `SELECT 1` com o acesso da aplicação. |
| Coleta da VPS | Em 24/11, a coleta concluiu às 04h24 e exportou o CSV e o snapshot Fundamentus com 280 linhas, 32 aprovadas no filtro. É a última execução conferida neste registro. Para avaliar atualidade, consulte o timer, o journal e a data do snapshot persistido na VPS. |
| Dados financeiros | A [auditoria cruzada de 28/11](auditoria-cruzada-planilha-2026-11-28.md) confirmou 11 notas e 14 negócios. Em produção, a venda de BBASW160 registrou R$ 309,60 de prêmio após despesas e R$ 46,44 de provisão. Os dois exercícios da nota 36040911 foram aplicados e conferidos. A base registra o débito líquido de R$ 108.512,40 e a entrada de 5.100 BBDC4 e 1.000 BBAS3. |
| Covered Call | As baixas por expiração de BBASK266, CMIGK130 e KLBNK196 foram feitas nos formulários de produção e verificadas no PostgreSQL. As reservas de 2.300 BBAS3, 2.600 CMIG4 e 1.000 KLBN11 foram liberadas. |
| Opções compradas | GOAUK13, ITSAK1 e WEGEK537 foram encerradas pelas notas Clear. O banco confirmou os três débitos de compra preservados, três créditos de venda de R$ 345,49 ao todo e resultado de −R$ 37,58, com as despesas individuais conhecidas. |

## Pendências com evidência

Em 28/11, o Ranking diário ficou no carregamento após um HTTP 500 em
`/partial/ranking`. O log da VPS registrou a conversão de texto vazio para
`REAL`. A consulta somente leitura encontrou 45.407 alvos de duplicação
ausentes em 61.045 linhas no snapshot de 26/11. A correção trata ausências
nas consultas diária e recorrente e exibe erro com tentativa de recarregar.
Após o release `de2ea67`, a consulta diária devolveu resultados e a contagem
de datas para a janela de 200 dias excedeu 40 segundos. A consulta revisada
usa o índice existente para encontrar as datas distintas e busca os dados
completos só das séries selecionadas. Antes do release `4251618`, a versão
final consultou as 126 datas e devolveu as 15 séries solicitadas em 3,56
segundos na medição somente leitura. Depois do release, a sessão autenticada
no Chrome carregou o snapshot de 26/11, a recorrência de 200 dias e as seções
de posições abertas com o filtro BOVA. O incidente do Ranking diário está
encerrado. A próxima conferência de novembro está na tabela abaixo.

| Prioridade | Próximo passo e critério |
| --- | --- |
| Conciliação e avisos | A [auditoria de 30/11](auditoria-avisos-2026-11-30.md) reproduziu o falso alerta da ITSAK1 em Posições e dois avisos incorretos sobre a operação em Auditoria. Também confirmou problemas nos indicadores de cobertura, na exibição das notas compartilhadas e no rótulo fiscal das baixas. A primeira entrega do plano corrige a conciliação das opções compradas e esclarece os indicadores. Validar as três baixas de novembro e uma divergência real em teste, depois conferir Posições, Auditoria e Desempenho na sessão autenticada. |
| Conferência visual de novembro | Cash-Covered Put e Covered Call conferidas na sessão autenticada em 28/11. Em Posições, falta conferir GOAUK13, ITSAK1 e WEGEK537 nas baixas do mês. O controle do navegador foi interrompido ao abrir a aba. A consulta anterior ao banco confirmou as três baixas. [Evidência e próximo passo](auditoria-novembro-2026.md#conferência-das-telas-em-2811) |
| Apuração de novembro | Conferir o tratamento fiscal dos prêmios de PUTs exercidas, as despesas e a cobertura de todas as notas antes de fechar o mês. As vendas à vista de SAPR4, LFTB11 e LLFT11 e os aluguéis constam na auditoria cruzada. Verificar sua representação atual e definir os efeitos no caixa, garantia e fiscal antes de lançar. [Recorte documental](auditoria-cruzada-planilha-2026-11-28.md#valores-conferidos) |
| Fluxos na interface | Exercício conjunto de PUTs com despesa global e venda integral de opção comprada por nota foram aplicados pelos comandos versionados do README. Validar o que aparece nas telas e levantar a paridade dos formulários para o investidor realizar essas operações diretamente. |
| 1. Apuração de outubro de 2026 | A [auditoria de outubro](auditoria-outubro-2026.md#validação-e-continuação-necessária) documenta três vendas à vista que ficaram fora da tela DARF. O estoque já foi baixado e o acréscimo de garantia já foi lançado. Planejar evento fiscal da venda com custo declarado identificado, despesa única por nota, prévia e prova de idempotência e rollback. Conciliar IRRF, despesas e completude documental antes do fechamento. |
| 2. Garantia e despesas compartilhadas | Separar garantia em investimentos de dinheiro e representar pendências de despesa por perna. Preservar os lançamentos já conciliados e pedir evidência antes de interpretar depósitos históricos como duplicidade. Veja as decisões da [auditoria de setembro](auditoria-setembro-2026.md#execução-em-05102026--registros-sincronizados-após-autorização) e da auditoria de outubro. |
| 3. Atualização de mercado | O [coletor](../opcoes/scraper/run.py) pode concluir com itens pendentes no checkpoint ou falha na inicialização da persistência. O [ciclo](../deploy/scripts/run_scrape_cycle.sh) marca sucesso pelo código de saída. Planejar status de cobertura parcial e confirmar a persistência da data esperada. Os formulários já cobrem posições e estoque. Para disparar a coleta pela web, ainda é preciso definir quem pode usar a função e reaproveitar o ciclo com bloqueio e acompanhamento. |
| 4. Gravação e migrações | Alguns acessos inicializam schema/tabelas. A CLI `position add/close` ainda usa caminhos legados; na baixa, posição e efeito financeiro são chamadas separadas. Evoluir para migrações explícitas e para as mesmas garantias transacionais dos formulários. Veja [`cli.py`](../opcoes/cli.py), [`portfolio.py`](../opcoes/portfolio.py) e o [plano de estabilização](plano-estabilizacao-auditoria.md). |
| 5. Publicação e recuperação | O `release.ps1` consulta o CI do SHA local no GitHub antes de chamar a VPS. O script remoto busca a ponta de `main` e a comparação do SHA ocorre depois do rebuild. Planejar que a VPS receba e confira o SHA aprovado antes de trocar os containers. Registrar também a prova de restauração do backup em ambiente isolado. |

Para setembro, prevalece a seção de [execução de 05/10](auditoria-setembro-2026.md#execução-em-05102026--registros-sincronizados-após-autorização). Ela confirma a baixa de `KLBNJ196` e a representação das dez execuções das quatro notas conferidas. Use a [continuidade](continuidade.md) para localizar comandos, regras e testes.
