![Aureon](assets/Aureon.png)

# Aureon · Inteligência patrimonial

Painel pessoal de renda fixa com cotações do Tesouro Transparente, cadastro de lotes, simulações de reinvestimento e alertas. Python 3.12 e interface web sem dependências externas.

## Instalação local com Docker Compose

1. Copie `.env.example` para `.env`. Configure uma senha exclusiva com pelo menos 16 caracteres em `APP_PASSWORD`.
2. Se usar a API, gere duas chaves diferentes com `openssl rand -hex 32`, uma por execução. Use `READ_API_KEY` para leitura e `LOT_API_KEY` para inclusão. Deixe-as vazias para desabilitar esses tokens.
3. Execute `docker compose up -d --build` e abra [o painel local](http://127.0.0.1:8000). O usuário padrão é `investidor`.
4. Para acesso externo, configure um proxy reverso com HTTPS. Mantenha a porta 8000 restrita ao host.

## Dados e integração

O volume `carteira` guarda a carteira e as cotações. Exporte backups pelo Guia. Não execute `docker compose down -v` se quiser preservar os dados. Este Compose é para uma instalação nova. Ao atualizar uma VPS existente, preserve o volume, as credenciais e a rede do proxy existentes.

Consulte o [guia da API](Integracao-Muse.md). Substitua a URL de exemplo pela da sua instalação. A consulta de cotações requer acesso à internet.

## Limitações

A carteira é compartilhada entre dispositivos autenticados. Cotações diárias e projeções são estimativas. Títulos com cupons semestrais ficam fora dos totais líquidos. Ofertas privadas exigem preenchimento manual. O aplicativo não envia ordens de compra ou venda.
