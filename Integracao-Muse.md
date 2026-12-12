# Integração HTTP da carteira
Base https://seu-dominio.example/api/v1

Configure duas credenciais separadas em um cofre de segredos. Envie Authorization com valor Bearer seguido de espaço e da chave. Nunca coloque chaves no prompt ou na URL. Use HTTPS. Datas da API em AAAA-MM-DD, valores numéricos sem símbolos, taxas em pontos percentuais. O painel exibe datas brasileiras.

- READ_API_KEY para GET /market e GET /alerts. Alertas são estimativas para títulos vinculados sem cupons com dados recentes, quantidade e PU de compra. Não cobrem a carteira toda.
- LOT_API_KEY para POST /lots/validate (simulação) e POST /lots (adiciona uma posição, sem compra financeira). Content-Type application/json. Não permite alterar ou apagar o restante da carteira.

## Procedimento
1. Leia o comprovante. Se faltarem informações, pergunte. Nunca invente valores ou use a taxa de hoje como taxa contratada.
2. Para Tesouro, consulte /market e confirme nome e vencimento exatos. Use quote_id da resposta e asset TD. Inclua quantity e, se disponível, purchasePU. A API deduz nome, basis e end. Para cadastro manual, omita quote_id e informe name, basis e end. code é opcional e não substitui o vínculo. Para taxa de venda manual use market, para resgate bruto use quote. Em datas posteriores à compra, envie acc acumulado e market ou quote. Confirme se a cotação é recente.
3. Envie o JSON para /lots/validate. Confira o objeto lot devolvido. Para registrar, envie o JSON original confirmado a /lots uma única vez. request_id deve ser único por compra e estável nos reenvios. HTTP 201 indica inclusão. Em 409 confira a posição existente. Em 422 corrija o campo. Em 403 confira a credencial.
4. Recarregue a carteira no navegador após uma inclusão externa.

## Exemplo fictício para validação
```json
{"request_id":"exemplo-lca-001","asset":"LCA","basis":"cdi","tax":"exempt","name":"LCA de exemplo","buy":"2026-12-01","eval":"2026-12-01","end":"2028-12-01","amount":1000,"rate":95,"infl":12,"acc":0,"agent":0,"target":80}
```
Produtos privados aceitos em asset são CDB, LCI, LCA, CRI e CRA. Confira tax com o titular, standard para tabela regressiva ou exempt para IR isento. Para TD use standard. basis fixed usa rate anual e infl e acc iguais a zero. cdi usa rate como percentual do CDI. plus, ipca, selic e igpm usam rate como adicional anual. infl contém a hipótese anual do índice de referência, acc a variação acumulada desde a compra. Não confunda uma projeção com um dado contratado. Custos opcionais em cost (reais) e agent (% ao ano). Meta target em percentual de lucro. O modelo não reproduz fluxos de cupons, amortizações nem todos os regimes tributários. Não inclua papéis com pagamentos periódicos como se fossem de pagamento único.
