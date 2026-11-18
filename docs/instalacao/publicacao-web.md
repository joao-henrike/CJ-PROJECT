# Publicação web sem comprar domínio

[Instalação](README.md) · [Roadmap](../roadmap/melhorias-planejadas.md)

O modo de vitrine pública usa Cloudflare Quick Tunnel, com endereço HTTPS aleatório terminado em **trycloudflare.com**, gratuito e temporário. Não exige conta ou aquisição de domínio, nem abrir portas no roteador. O processo local e a conexão devem ficar ativos. Não há garantia de nome fixo, disponibilidade ou SLA.

A escolha é intencional: esta etapa publica **somente a vitrine acadêmica estática**, em processo separado na interface loopback. Nenhuma rota é encaminhada para o banco, login/cadastro, APIs, console administrativo, SSH, Docker ou monitoramento. Não utilizar credenciais ou dados pessoais reais. O HTTPS público termina no provedor do túnel; o trecho final até o processo estático é HTTP local em loopback. O HTTPS original do CJ BANK não é alterado.

## Executar no Debian/Kali

Instale cloudflared conforme [downloads oficiais](https://developers.cloudflare.com/tunnel/downloads/). Execute como usuário normal, na raiz do clone:

~~~bash
git pull --ff-only origin main
python3 scripts/serve-public-showcase.py --check
python3 scripts/serve-public-showcase.py --publish
~~~

Compartilhe apenas o endereço real informado pelo processo cloudflared, não um exemplo. Confirme pelo celular em outra rede. Ctrl+C encerra a publicação. O endereço pode mudar em cada execução.

Para testar sem publicar:

~~~bash
python3 scripts/serve-public-showcase.py --local
~~~

Vitrine em http://127.0.0.1:18787 durante a execução. Porta local alternativa opcional via --port. O script não instala software e não altera configurações existentes. Se houver uma configuração Cloudflare pré-existente, ele interrompe em vez de substituí-la.

## Próxima etapa: demonstração interativa

A aplicação original permanece privada. A abertura da demonstração interativa ainda exige ambiente isolado com dados fictícios, acesso por convite, controles de autorização, revisão e testes reais de segurança, conforme backlog. Não encaminhar diretamente as portas da stack bancária local pelo túnel. O domínio local cjbank.com continua um alias privado, não um domínio DNS autorizado.

Fonte: [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).
