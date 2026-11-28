# Auditoria parcial de novembro de 2026

Conferência em 28/11/2026. Revisadas visualmente sete páginas de dois PDFs,
com quatro notas de negociação. A produção (`44ce33f`) foi consultada por SSH
em transação PostgreSQL somente leitura. A identidade do schema operacional
foi conferida pelos IDs e tickers já conciliados em outubro. O recorte inclui
somente posições e movimentos reais. Até esta etapa, nenhuma gravação na VPS.

## Notas conferidas

| Corretora e nota | Pregão | Liquidação | Venda | Despesas | Crédito líquido |
| --- | --- | --- | --- | ---: | ---: |
| BTG 35593069 | 03/11 | 04/11 | 1.000 BBASW160 a R$ 0,31 | R$ 0,40 | R$ 309,60 |
| Clear 148155256 | 03/11 | 04/11 | 133 GOAUK13 a R$ 1,50 | R$ 0,25 | R$ 199,25 |
| Clear 149013350 | 13/11 | 16/11 | 102 ITSAK1 a R$ 0,70 | R$ 0,07 | R$ 71,33 |
| Clear 149247239 | 17/11 | 18/11 | 100 WEGEK537 a R$ 0,75 | R$ 0,09 | R$ 74,91 |
| Total | | | R$ 655,90 brutos | R$ 0,81 | R$ 655,09 |

Os créditos representam as quatro notas, com despesas individualizadas.
A nota BTG indica R$ 0,01 de IRRF e imprime líquido de R$ 309,60. A retenção
efetiva precisará de conciliação com o extrato. As notas cobrem negócios até
17/11 e, por si, deixam em aberto recompra, exercício e completude do mês.

## Cruzamento com a produção

| Posição | Registro encontrado | Tratamento |
| --- | --- | --- |
| BBASW160 | Ausente | Venda documentada. Confirmar o destino da operação antes de criar uma posição retroativa com colateral. A nota mostra prazo 11/26. A [B3 identifica a série como PUT](https://arquivos.b3.com.br/bdi/download/bdi/2026-11-12/BDI_03-4_20261112.pdf) e o [calendário oficial](https://www.b3.com.br/main.jsp?lumPageId=8A6882694E91F2D4014E92D6BA5C158F) indica vencimento mensal em 19/11. Conferir strike na data de referência e evidência de eventual exercício. |
| #7 GOAUK13 | Aberta, comprada, 100 a R$ 0,69 | A nota vende 133. Reconciliar a diferença de 33 e o custo pelo documento de ajuste ou compra adicional. |
| #9 ITSAK1 | Aberta, comprada, 100 a R$ 0,64 e R$ 0,07 de taxas | A nota vende 102. Reconciliar a diferença de 2 e o custo pelo documento de ajuste ou compra adicional. |
| #4 WEGEK537 | Aberta, comprada, 100 a R$ 2,50, débito de R$ 250,00 no ledger | A nota é compatível com baixa total. A venda líquida de R$ 74,91 implica perda de R$ 175,09 com o custo de entrada cadastrado. A baixa depende de um fluxo que grave o crédito da venda e preserve as despesas. |
| #78 BBASK266, #79 CMIGK130, #80 BBDCW189, #83 KLBNK196 | Vendidas, abertas, vencimento registrado em 19/11 | Confirmar o destino individual pelas notas, extrato ou declaração. A baixa por expiração, exercício e recompra afeta o caixa, a garantia ou o estoque de modo distinto. |

A consulta encontrou zero lançamentos no ledger e zero eventos de estoque
em novembro. Os prêmios de #78, #79, #80 e #83 já estão no ledger de outubro.
A garantia de #80 é R$ 92.922,00, e #78, #79 e #83 ainda reservam em conjunto
5.900 ações e units. Qualquer mudança dessas reservas depende da baixa correta.
As opções compradas #5 ITUBE542 e #57 KLBNK171 têm referências públicas de
vencimento em 2027. Preserve-as abertas na ausência de prova de saída.
[ITUBE542 na B3](https://arquivos.b3.com.br/bdi/download/bdi/2025-09-25/BDI_03-2_20250925.pdf)
e [KLBNK171 na B3](https://bvmf.bmfbovespa.com.br/cias-listadas/Titulos-Negociaveis/DetalheTitulosNegociaveis.aspx?cb=KLBN&idioma=pt-BR&or=res&tip=I).

As diferenças de GOAUK13 e ITSAK1 são compatíveis com bonificações de dezembro
de 2025, posteriores aos cadastros das compras. A B3 documenta a proporção
de 0,3333 ação por ação de GOAU4, e a Itaúsa documenta 2 novas ações por 100.
Essa correspondência é uma hipótese de ajuste das duas posições de opções.
Confirme a quantidade e o custo remanescente pelo demonstrativo da corretora
ou pelo histórico da posição antes de alterar o cadastro.
[GOAU4 na B3](https://www.b3.com.br/data/files/7F/F4/83/CB/DA85C91068F985C9AC094EA8/Edital%20-%20Leilao%2018.02%20_085_%20-%20%20Bonificacao.pdf)
e [bonificação da Itaúsa](https://ri.itausa.com.br/informacoes-financeiras/remuneracao-aos-acionistas/).

## Próxima execução

1. Confirmar o desfecho das cinco opções vendidas acima e a origem das quantidades adicionais nas duas vendas da Clear.
2. Planejar a baixa de opção comprada. O fluxo atual em [`finance.py`](../opcoes/finance.py) calcula `REALIZED`, mas não cria `SELL` da opção comprada e pode alterar o tratamento da taxa de aquisição. A baixa deve preservar o `BUY` original e gravar o crédito líquido da venda e o resultado, uma vez e na mesma transação, com teste de rollback. Evitar crédito avulso como substituto.
3. Aplicar somente fatos conciliados. Conferir estados, recibos ou revisões, lançamentos no caixa, reservas e apuração. A apuração fiscal de novembro permanece aberta.

Identificação das fontes por SHA-256, sem anexar PDFs ou dados cadastrais:

- BTG: `aa34337a8f007b8d2ddf9bd5e781890939d84d12c4a78f6287f48e5fcfe49b70`.
- Clear: `c0f206e2906f538304039858011b0bae7dd648a379613b53cce25a59db6cf436`.
