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

## Radar de venda antecipada

Consulte `GET /api/v1/alerts` com a credencial de leitura a cada hora, por exemplo aos 10 minutos de cada hora de Brasília. A coleta é horária e as cotações são diárias. Confira `quote_date`, `updated` e `error`. Em erro, dados futuros ou desatualizados, suspenda notificações e preserve o estado anterior. A ausência de um lote na resposta não significa que a captura caiu. A API não envia mensagens.

Em `POST /api/v1/lots/validate` ou `POST /api/v1/lots`, adicione opcionalmente ao lote `"radar":65,"pre_meta":75,"target":80`. No painel, abra **Editar título → 3. Meta, radar e custos adicionais**. Lotes antigos recebem os padrões em memória. São percentuais, com 0 < radar < pre_meta ≤ 100 e 0 ≤ target ≤ 100.

Se pre_meta ≥ target, a pré-meta efetiva fica em 15/16 da meta e o radar efetivo é reduzido na mesma proporção (radar original dividido pela pré-meta original, vezes a pré-meta efetiva). Com os padrões e meta de 64%, ficam 52%, 60% e 64%. Meta zero desativa as duas faixas intermediárias. A configuração original fica preservada.

Cada alerta traz `lot_id` estável, `id` no formato anterior, `kind`, `title`, `quote_date`, `net_estimate`, `maturity_estimate`, `capture`, `days_remaining`, `ir`, `estimated`, `updated`, `error` e os limites efetivos `radar`, `pre_meta`, `target`. O envelope mantém `alerts`, `updated` e `error`. A captura é uma fração (0,68 significa 68% do lucro líquido projetado). As regras usam valores sem arredondamento, em ordem de prioridade.

| kind | Critério | Ação sugerida |
| --- | --- | --- |
| prejuizo | Líquido estimado abaixo do capital aplicado | Sinalizar perda |
| acompanhamento | Sem lucro projetado positivo e sem prejuízo atual | Aguardar |
| meta | Captura ≥ meta | Revisar a posição |
| pre_meta | Pré-meta ≤ captura < meta | Rodar o comparador de troca |
| radar | Radar ≤ captura < pré-meta | Acompanhar de perto |
| acompanhamento | Captura abaixo do radar, sem prejuízo | Aguardar |

`distance_pp` indica quantos pontos percentuais faltam para a meta. `distance_brl` indica a diferença em reais entre o capital acrescido da parcela desejada do lucro projetado e o líquido atual. Ambos param em zero quando a meta é atingida e são nulos quando a captura é indefinida. Os valores monetários são estimativas. Consumidores com enum fechado devem admitir os dois novos valores de kind.

### Deduplicação no Muse

Mantenha por lot_id o conjunto persistente de faixas já notificadas. Notifique apenas a faixa atual de radar, pre_meta ou meta e marque-a após entrega. Não repita ao mudar a data e não dispare alertas de faixas inferiores numa queda. Se houver salto, marque as faixas inferiores como ultrapassadas. Reinicie o ciclo apenas na passagem de captura ≥ 60% para < 60%, com duas leituras válidas. Para radar efetivo abaixo de 60%, use a passagem abaixo do próprio radar como reset para evitar duplicatas. Nunca use só o id diário para deduplicar. Nenhuma notificação autoriza uma ordem de venda.
