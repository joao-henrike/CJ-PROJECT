# Publicação web sem comprar domínio — Docker

[Instalação](README.md) · [Roadmap](../roadmap/melhorias-planejadas.md)

Tudo que roda no host está dentro do ecossistema Docker do CJ BANK. O subprojeto complementar usa o arquivo de Compose dedicado, com nome padrão cj-project-public, independente dos volumes e redes do banco. Não exige instalar cloudflared no host, criar conta ou comprar domínio. Cloudflare fornece o trecho público e a URL HTTPS temporária terminada em trycloudflare.com.

## Iniciar e administrar

Na raiz do clone, com Docker e Compose disponíveis:

~~~bash
git pull --ff-only origin main
sudo bash scripts/public-web.sh start
~~~

O comando sobe os containers public-showcase e cloudflared em segundo plano, aguarda o endereço do processo atual e imprime a URL quando disponível. Compartilhe somente o endereço real, após testar de uma rede externa. Se já tiver acesso autorizado ao Docker, omita sudo.

~~~bash
sudo bash scripts/public-web.sh status
sudo bash scripts/public-web.sh url
sudo bash scripts/public-web.sh logs
sudo bash scripts/public-web.sh check
sudo bash scripts/public-web.sh stop
~~~

O comando check valida Compose e roda os testes HTTP em um container efêmero, sem iniciar túnel. Stop interrompe apenas os dois serviços públicos; não apaga volumes nem encosta no banco. A configuração .env privada não é carregada pelo script. Para múltiplos clones, escolha um nome distinto terminando em -public via CJ_PUBLIC_PROJECT e mantenha o mesmo nome em todos os comandos.

## Arquitetura e limites

Visitante HTTPS → Cloudflare → conexão de saída cloudflared → public-showcase por HTTP em rede Docker interna. Apenas o conector tem rede adicional de saída. Não há portas publicadas, acesso ao Docker socket, segredos ou bind mounts de runtime. A imagem própria copia apenas quatro arquivos públicos com permissões fixas, e o contexto de build é restrito por Dockerfile.dockerignore. A vitrine serve exclusivamente três recursos aprovados, rejeita métodos de escrita e não recebe credenciais ou dados pessoais.

O portal original continua em HTTPS local cjbank.com. HTTPS público termina na Cloudflare; o trecho final está limitado à rede interna do subprojeto. O conector usa imagem oficial com tag 2026.11.1; Python usa a série 3.12 Alpine. Tags não são digests imutáveis; revise versões e atualizações. A configuração mantém reinício unless-stopped, mas a URL pode mudar após reinício. Quick Tunnel não oferece SLA e destina-se a testes; não registrar o endereço como permanente.

A demonstração bancária interativa permanece privada até existir instância isolada com dados fictícios, acesso controlado e validação de segurança. Não apontar este túnel para gateway, banco, painel ou instalação existente. O domínio local não foi comprado e não é DNS público.

## Validação

CI verifica o contrato Compose efetivo, as 16 verificações de rotas HTTP e a subida real do container com healthcheck, em projeto temporário; não cria túnel externo. Em caso de falha, start imprime logs e estado de saúde. A validação do conector em execução, origem e HTTPS real precisa ocorrer no host. O modo anterior Python no host continua disponível para desenvolvimento local, mas não é necessário neste fluxo Docker.

Fontes oficiais: [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) · [Imagem cloudflared](https://hub.docker.com/r/cloudflare/cloudflared).
