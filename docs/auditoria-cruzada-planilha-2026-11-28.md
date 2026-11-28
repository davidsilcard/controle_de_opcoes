# Auditoria cruzada com a planilha em 28/11/2026

Esta comparação registra o estado anterior às baixas. Consulte a
[execução em produção](auditoria-novembro-2026.md#produção-em-2811) para as
operações já gravadas e o [estado operacional](estado-operacional.md) para
as pendências atuais.

Escopo. Abas de regras, base documental, auditorias de outubro e novembro e
controles de compra e venda da planilha Minhas Ações. Conferência com a revisão
V2 da referência Opções2026, notas Clear já analisadas, ZIP original BTG de
novembro e consultas ao PostgreSQL da VPS em transação somente leitura. A
planilha, os registros financeiros da VPS e o código foram preservados.

## Parecer sobre a metodologia

- A metodologia de pesquisa, preservação e conciliação consta nas linhas
  27–41 de `REGRAS_CONTROLE_OPCOES` e nas seções 2-A a 2-C da revisão V2.
  Regra válida para a aplicação, agora referenciada pelo AGENTS.md. O arquivo
  V2 foi localizado e lido em Downloads. Sua anexação e as instruções internas
  do outro projeto continuam sem verificação.
- A regra de prêmio distingue a entrada de caixa na liquidação, o resultado e
  a baixa. O método permite documentar expiração provável por mercado sem
  exigir um documento que normalmente não existe. Para exercício ou recompra,
  o que foi registrado na corretora define os efeitos na conta.
- A fórmula de `controle-compra-put!A8:G8` busca a nota 34836403, ticker
  PETRT430, compra e mercado de opção de venda, e exige um único resultado.
  A aplicação também classifica PETRT430 como PUT comprada e registra o débito
  de R$ 1.502,00. Na expansão do método, inclua corretora e pregão na chave e
  trate explicitamente notas com várias execuções do mesmo contrato.

## Valores conferidos

| Novembro, liquidações até 24/11 | Valor líquido | Situação na aplicação |
| --- | ---: | --- |
| Quatro vendas de opções | +R$ 655,09 | BBASW160 ausente e vendas de GOAUK13, ITSAK1 e WEGEK537 sem baixa. |
| Vendas à vista SAPR4, LFTB11 e LLFT11 | +R$ 106.112,13 | Nenhum evento de novembro. ETFs estavam fora da representação operacional escolhida. Tratar venda à vista e garantia separadamente. |
| Dois exercícios de PUT, nota BTG 36040911 | -R$ 108.512,40 | BBDCW189 #80 ainda aberta, R$ 92.922,00 de garantia registrada. BBAS3 ainda com 2.300 no estoque consolidado e sem lote consolidado de BBDC4 na consulta. |
| Quatro notas de aluguel, cinco negócios | +R$ 2,31 | Nenhum lançamento de novembro. Valor nominal de empréstimo e remuneração têm naturezas diferentes. |
| **Fluxo líquido das 11 notas e 14 negócios** | **-R$ 1.742,87** | Recorte documental com liquidações até 24/11. Caixa da corretora e resultado fiscal integral exigem outras fontes e apuração própria. |

As notas BTG de vista e exercício foram conferidas no PDF original. As
cópias marcadas como resumo ficaram fora da contagem. A nota 36040911 mostra
compra de 1.000 BBAS3 a R$ 15,54 e 5.100 BBDC4 a R$ 18,20 em 19/11, com
liquidação em 24/11. Bruto R$ 108.360,00, despesas compartilhadas R$ 152,40.
O prêmio de BBASW160 corresponde a R$ 309,60 líquidos em 04/11. O prêmio
bruto de BBDCW189 de R$ 2.856,00 já consta na VPS em outubro. A soma de
R$ 3.166,00 indicada pela planilha é resultado bruto da perna de opções.

Os snapshots da VPS mostram BBDCW189 a R$ 18,22 de 21/10 até 03/11 e
R$ 18,20 a partir de 04/11. A mudança coincide com a data ex-direito do JCP
mensal de BBDC4. O exercício a R$ 18,20 é fato documental. A associação do
ajuste ao JCP é sustentada pela data e magnitude, sem circular da série
conferida. Preserve o strike de referência e o valor efetivo de exercício.
[Calendário do Bradesco](https://api.mziq.com/mzfilemanager/v2/d/80f2e993-0a30-421a-9470-a4d5c8ad5e9f/df711419-19d5-3c86-c280-2810d477e8c2?origin=2)

## Onde os controles divergem

- **Prêmios brutos acumulados.** R$ 8.584,00 de CALL vendida coincidem. Em
  PUT vendida, R$ 7.274,00 na VPS × R$ 7.584,00 na planilha. Os R$ 310,00
  de diferença correspondem exatamente à venda ainda ausente de BBASW160.
  A comparação é de bruto, antes de despesas ou provisões.
- **Datas.** O ledger tem uma data de movimentação. Para CMIGP137 #46, a
  planilha registra pregão em 31/03 e liquidação em 01/04, mas a VPS guarda
  pregão e `PREMIUM` em 06/04, com o mesmo líquido de R$ 16,99. Referência
  Clear 133356719. Revisar essa posição pelo original antes de corrigir.
  Para BBDCW189, o crédito na VPS usa 21/10, e a nota informa liquidação
  22/10. Para extrato de caixa, preservar pregão e liquidação como campos
  distintos e evitar backfill de liquidações por regra genérica.
- **Três CALLs vendidas com vencimento em novembro.** Ambos mantêm a baixa em
  aberto para BBASK266, CMIGK130 e KLBNK196. Preços da B3 e a cobertura das
  notas sustentam expiração provável OTM. A versão publicada da aplicação
  sinaliza baixa pendente e mantém as reservas. A planilha ainda diz aberta.
  [Regras da B3](https://b3.com.br/pt_br/produtos-e-servicos/negociacao/renda-variavel/opcoes-sobre-acoes.htm)
- **CALLs compradas.** A planilha encerrou WEGEK537 e mantém GOAUK13 e ITSAK1
  pendentes de conciliação da quantidade. A aplicação mantém as três abertas.
  As vendas liquidadas somam R$ 345,49, com crédito individual documentado.
  Em WEGEK537, perda bruta R$ 175,00 e R$ 175,09 após a taxa individual da
  saída, antes de taxa compartilhada de compra. O usuário confirmou os ajustes
  de GOAUK13 e ITSAK1. Os ajustes conciliados e os R$ 137,90 de resultado
  bruto combinado estão na [auditoria de novembro](auditoria-novembro-2026.md#cruzamento-com-a-produção).
  Preserve o custo de origem e registre fluxos de frações apenas com evidência.
- **Posição presente só na aplicação.** KLBNK171 #57, 100 CALLs e custo bruto
  R$ 316,00, tem referência Clear 137259922 no cadastro. A série não aparece
  no controle de compra de CALL nem na busca na base documental examinada.
  A reconciliação depende da nota original. Preserve o registro até conferir
  a origem da diferença.
- **Outubro.** Opções e operações à vista coincidem nos totais das notas já
  conciliadas. A planilha acrescenta R$ 8,84 líquidos de aluguéis e totaliza
  -R$ 3.994,60 no recorte. A omissão das vendas à vista na apuração da aplicação
  permanece registrada na [auditoria de outubro](auditoria-outubro-2026.md).

## Correções a preparar

Em 28/11, o Computer Use confirmou no Chrome autenticado que o Cash-Covered
Put mostra BBDCW189 com R$ 92.922,00 reservados e a confirmação de exercício
instrui a distribuir despesas de notas com várias compras. Essa instrução
conflita com o tratamento da nota 36040911, que tem R$ 152,40 de custo global.
O Covered Call mostra as três reservas em baixa pendente e oferece a ação
de expiração. Foram abertas e fechadas as prévias sem confirmar os formulários.

1. Separar cadastro de prêmio do desfecho. Registrar BBASW160 uma vez e
   preparar a aplicação atômica das duas baixas da nota 36040911. O fluxo
   [`assign_put`](../opcoes/flows.py) parte do strike resolvido da posição,
   rejeita valor enviado divergente e exige taxa numérica por exercício. A
   nota tem apenas a despesa global. Usar o preço de exercício documentado,
   preservar o strike histórico e aplicar o custo compartilhado uma vez,
   sem atribuir valores individuais. O reparo legado de exercício opera sobre
   registros já fechados e não substitui esse fluxo para uma posição aberta.
2. Na baixa de opção comprada, preservar o `BUY` original, gravar o crédito
   `SELL` e o `REALIZED` de modo atômico e idempotente. O fluxo atual em
   [`finance.py`](../opcoes/finance.py) não lança esse `SELL` e pode suprimir
   custo individual da entrada. Testar também ajuste de quantidade sem compra
   fictícia e despesa da saída separada da entrada.
3. Modelar datas de liquidação e movimentações de ativos e garantia com sua
   própria origem. Reconciliar estoque, caixa e provisões após cada etapa.
   Validar em PostgreSQL descartável antes de publicar e reapurar o mês.

PDF BTG À Vista/Termo, SHA-256
`6b85143ed5d1f813be9e0b4d8e314e9351a4d2755ccad3aff94e2d75430bdd2d`.
PDF BTG Aluguel, SHA-256
`f21bb0f5b850d4d41d3175e1b08c6a5866e8e3a30fa142059e1633bae6c54b91`.
