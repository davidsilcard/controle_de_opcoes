# Auditoria parcial de novembro de 2026

Atualização em 28/11. A [auditoria cruzada com a planilha](auditoria-cruzada-planilha-2026-11-28.md) ampliou o recorte de quatro para 11 notas e confirmou no PDF os exercícios de BBASW160 e BBDCW189. Para o desfecho das PUTs e o fluxo documental, prevalece essa conferência posterior.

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
| BBASW160 | Ausente | Venda documentada. Snapshots da VPS de 03/11 e 04/11 confirmam strike de R$ 15,54 e vencimento em 19/11. A [B3 identifica a série como PUT](https://arquivos.b3.com.br/bdi/download/bdi/2026-11-12/BDI_03-4_20261112.pdf). Confirmar a destinação na conta antes de gravar a venda e a baixa. |
| #7 GOAUK13 | Aberta, comprada, 100 a R$ 0,69 | A nota vende 133, quantidade conciliada com a bonificação de GOAU4. Preservar os R$ 69,00 de prêmio pago e a quantidade de abertura. |
| #9 ITSAK1 | Aberta, comprada, 100 a R$ 0,64 e R$ 0,07 de taxas | A nota vende 102, quantidade conciliada com a bonificação de ITSA4. Preservar o custo conhecido de R$ 64,07 e a quantidade de abertura. |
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

O usuário confirmou que as quantidades de GOAUK13 e ITSAK1 mudaram por
ajuste e informou que não tem notas do ajuste. As quantidades executadas
estão nas notas da Clear e são compatíveis com bonificações de dezembro de
2025. A B3 documenta a proporção de 0,3333 ação por ação de GOAU4, e a Itaúsa
documenta 2 novas ações por 100. Preserve o custo de aquisição registrado e
trate separadamente eventuais frações ou créditos amparados por extrato.
[GOAU4 na B3](https://www.b3.com.br/data/files/7F/F4/83/CB/DA85C91068F985C9AC094EA8/Edital%20-%20Leilao%2018.02%20_085_%20-%20%20Bonificacao.pdf)
e [bonificação da Itaúsa](https://ri.itausa.com.br/informacoes-financeiras/remuneracao-aos-acionistas/).

O [Manual de Procedimentos Operacionais da Câmara B3](https://www.b3.com.br/data/files/31/36/04/B4/A6A8C910F37907C9AC094EA8/MPO%20da%20Camara%20B3%20-%20Com%20marcas.pdf),
na seção de eventos corporativos de opções, prevê multiplicar a quantidade
pelo fator `1 + B` e aplicar o critério de quantidade inteira. A Câmara usa
truncamento quando o emissor não informa o critério e pode equalizar os totais
comprados e vendidos. O [fato relevante da Metalúrgica Gerdau](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1457673&numSequencia=982385&numVersao=1)
confirma a proporção de 0,3333 e a data-base de 18/12/2025. Os comunicados,
as duas notas de saída e a confirmação do usuário sustentam registrar 133 e
102 como quantidades ajustadas. A parte decimal teórica de GOAUK13 não
demonstra crédito na corretora.

| CALL comprada | Custo bruto original | Venda bruta | Resultado bruto | Resultado após despesas individuais conhecidas |
| --- | ---: | ---: | ---: | ---: |
| GOAUK13 | R$ 69,00 | R$ 199,50 | R$ 130,50 | R$ 130,25 |
| ITSAK1 | R$ 64,00 | R$ 71,40 | R$ 7,40 | R$ 7,26 |
| Total | R$ 133,00 | R$ 270,90 | R$ 137,90 | R$ 137,51 |

As despesas conhecidas são R$ 0,25 na venda de GOAUK13 e R$ 0,07 em cada
perna de ITSAK1. O total de R$ 137,51 ainda exclui a parcela eventualmente
atribuível à GOAUK13 na nota de compra compartilhada e qualquer efeito de
fração que venha a ser comprovado.

## Vencimento de 19/11

Comparação dos fechamentos oficiais com os strikes de referência. Nas CALLs,
o fechamento abaixo do strike indica expiração sem exercício automático. Nas
PUTs, a mesma relação indica exercício esperado se ainda estavam abertas.
[Boletim da B3](https://arquivos.b3.com.br/bdi/download/bdi/2026-11-19/BDI_00_20261119.pdf)
e [regras de exercício da B3](https://b3.com.br/pt_br/produtos-e-servicos/negociacao/renda-variavel/opcoes-sobre-acoes.htm).

| Série | Tipo | Fechamento do ativo | Strike de referência | Leitura do vencimento |
| --- | --- | ---: | ---: | --- |
| BBASK266 | CALL | BBAS3 R$ 14,30 | R$ 26,54 | Fora do dinheiro |
| CMIGK130 | CALL | CMIG4 R$ 10,94 | R$ 12,80 | Fora do dinheiro |
| KLBNK196 | CALL | KLBN11 R$ 16,94 | R$ 19,63 | Fora do dinheiro |
| BBASW160 | PUT | BBAS3 R$ 14,30 | R$ 15,54 | Dentro do dinheiro |
| BBDCW189 | PUT | BBDC4 R$ 13,83 | R$ 18,20 no exercício | Dentro do dinheiro |

## Produção em 28/11

- Baixadas por expiração na interface as CALLs BBASK266 (#78), CMIGK130 (#79) e KLBNK196 (#83), com data de 19/11. A conclusão decorre das cotações e das notas auditadas. O PostgreSQL confirmou as três baixas e R$ 4.663,75 de resultado após despesas individuais registradas, antes das despesas compartilhadas. A interface confirmou a liberação de 5.900 ações e units. Os prêmios já constavam em outubro.
- Cadastrada pela interface a venda de BBASW160 (#84) em 03/11, nota BTG 35593069. O PostgreSQL confirmou R$ 309,60 de prêmio após despesas e R$ 46,44 de provisão. A liquidação de 04/11 ficou no histórico da posição.
- A nota BTG 36040911 confirma 5.100 BBDC4 a R$ 18,20 e 1.000 BBAS3 a R$ 15,54, em 19/11 com liquidação em 24/11. O strike de abertura de BBDCW189 é R$ 18,22. O débito líquido de R$ 108.512,40 contém R$ 152,40 em despesas compartilhadas.
- Os dois exercícios foram registrados pelo fluxo de nota compartilhada do release `064dc8e`, recibo 28. O PostgreSQL confirmou os débitos de R$ 92.820,00 e R$ 15.540,00 e a despesa de R$ 152,40 uma única vez no lançamento 174. Estoque após o exercício: 5.100 BBDC4 e 3.300 BBAS3. Ambos os preços médios operacionais ficaram em revisão.
- O release `fa4eff4` foi publicado com CI PostgreSQL e Chromium aprovados. As vendas de GOAUK13 (#7), ITSAK1 (#9) e WEGEK537 (#4) foram registradas com os recibos 29, 30 e 31. O PostgreSQL confirmou as três baixas, os débitos originais 72, 71 e 70 e três créditos que somam R$ 345,49. O resultado combinado com as despesas individuais conhecidas foi de −R$ 37,58. Não foram lançadas frações de bonificação ou despesas sem suporte documental.
- A consulta posterior confirmou zero posições reais abertas da estratégia Cash-Covered Put. A conferência visual do pós-exercício e das vendas compradas ficou pendente porque o Computer Use parou ao identificar a aba no Chrome. A conferência visual das três expirações de Covered Call ocorreu durante as baixas.

## Próxima execução

1. Na próxima sessão autenticada no navegador, confirmar as três vendas (GOAUK13, ITSAK1 e WEGEK537) no resumo de baixas de novembro em Posições, conforme os recibos 29, 30 e 31.
2. Manter a apuração fiscal de novembro aberta. A aplicação ainda trata os prêmios das PUTs exercidas como resultado da baixa. Comparar a apuração com o custo fiscal das ações recebidas, que deve considerar o prêmio quando não há venda à vista no exercício. Revisar as despesas das notas e a completude das demais operações. [IN RFB nº 1.585, art. 60](https://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=67494)

## Conferência das telas em 28/11

- Em Cash-Covered Put, a sessão autenticada exibiu colateral real de R$ 0,00 e caixa disponível de R$ 4.080,91. Os avisos por ativo exibiram as baixas de BBDCW189 e BBASW160 em 19/11, com débitos de R$ 92.820,00 e R$ 15.540,00. O extrato da estratégia exibiu os dois exercícios e uma linha para as despesas compartilhadas da nota BTG 36040911.
- Em Covered Call, o estoque real exibiu 3.300 BBAS3 e 5.100 BBDC4, com zero unidades reservadas para cada ativo. As quantidades livres coincidem com os totais.
- Ao abrir Posições, o controle do navegador foi interrompido por falta de identificação confiável da URL no Windows. A conferência das três vendas na tela segue pendente. A evidência de gravação continua nos recibos e na consulta ao PostgreSQL da seção de produção.

Identificação das fontes por SHA-256, sem anexar PDFs ou dados cadastrais:

- BTG: `aa34337a8f007b8d2ddf9bd5e781890939d84d12c4a78f6287f48e5fcfe49b70`.
- Clear: `c0f206e2906f538304039858011b0bae7dd648a379613b53cce25a59db6cf436`.
