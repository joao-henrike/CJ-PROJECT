# CJ BANK — acesso HTTPS na rede local (LAN)

[Instalação](README.md) · [Projeto](../../README.md)

Modo opcional para laboratório isolado em uma rede própria/autorizada, com dispositivos de teste que aderem explicitamente à configuração. O frontend e as APIs originais são preservados. Não é banco real, não recebe dados pessoais, senhas reais ou dinheiro. O nome cjbank.com continua sendo um alias privado e pode coincidir com um domínio de terceiros; não utilizar em rede compartilhada ou para se passar pelo titular do domínio. Para ambientes comuns, prefira um nome reservado de laboratório como cjbank.test (requer configuração/certificado próprios).

## Subir

Requer o modo local HTTPS já funcional, Docker Compose, sudo, iproute2, Python 3, curl e OpenSSL. Pare qualquer exposição pública desnecessária. Identifique o IPv4 privado do servidor na interface da rede de laboratório:

~~~bash
ip -4 -br addr
~~~

Escolha o IP real da interface conectada, nunca um IP de Docker/VPN. Exemplo ilustrativo apenas:

~~~bash
bash scripts/lan-web.sh start 192.168.1.50
~~~

O script exige endereço RFC1918 atribuído a uma interface local, deriva a sub-rede, valida a CA/hostname e o HTTPS original, cria somente lan-edge e lan-dns, valida HTTPS na nova interface. Não altera .env, CA, arquivos do frontend, volumes, portas do roteador ou DNS global. O projeto Compose é o mesmo da instalação privada. O acesso original localhost continua disponível; o tunnel público continua separado. A borda LAN usa TLS clássico, não comprova PQC.

## Resolver o nome e confiar no certificado

O CoreDNS só responde ao alias de laboratório e recusa as demais consultas; não é um resolvedor de internet. Não o configure como DNS geral do roteador, não redirecione tráfego de outros usuários e não altere dispositivos sem consentimento. Configure somente a resolução específica do nome em dispositivos de teste para o IP retornado (hosts em desktop ou resolução condicional em rede de laboratório administrada); preserve o DNS normal para todos os demais nomes. O dispositivo móvel exige a mesma resolução específica; não funciona automaticamente apenas ao entrar no Wi-Fi. Não desabilite DNS seguro globalmente.

Use um perfil de navegador de teste/VM e confie explicitamente apenas na CA pública do próprio laboratório, após verificar sua fingerprint por canal confiável. Não instale CA privada em dispositivos de terceiros sem consentimento; nunca copie ca.key ou server.key. Remova a confiança e a resolução privada após os testes. Não ignore avisos de certificado. O domínio público, se existir, é distinto do laboratório.

Em cliente de teste com ferramentas DNS/TLS, confirme (substitua IP_DO_SERVIDOR pelo IPv4 real):

~~~bash
dig @IP_DO_SERVIDOR cjbank.com A +short
dig @IP_DO_SERVIDOR example.org A
curl --resolve cjbank.com:443:IP_DO_SERVIDOR --cacert ca.crt https://cjbank.com/tls-health
~~~

Esperado: IPv4 do host, REFUSED para o nome não atendido, tls-ok. Depois de configurar resolução e confiança, acesse https://cjbank.com no navegador de teste. Se ACL bloquear por tradução de origem do Docker, não desative nem amplie a restrição; revise rede e source IP. A publicação está vinculada ao IP privado selecionado e a ACL da sub-rede; isso não substitui isolamento de rede. Não crie port forwarding, UPnP ou túnel para esse IP. Reserve o IP no DHCP da rede de teste quando necessário.

## Operação

~~~bash
bash scripts/lan-web.sh status
bash scripts/lan-web.sh logs
bash scripts/lan-web.sh stop
~~~

Stop só interrompe lan-edge e lan-dns; não destrói volumes ou serviços existentes. Remova a configuração do alias e confiança dos clientes após desligar. Reiniciar o host não rearma automaticamente o modo LAN. Se a porta 53/443 estiver ocupada no IP selecionado, o script falha; não desative resolvedores/serviços do host automaticamente.

Validação: testes de seleção de IP e contrato Nginx, configuração Compose na CI. Funcionamento do DNS, confiança do navegador e operação real em outro dispositivo ainda exigem validação no ambiente autorizado.

Referências: [CoreDNS ACL](https://coredns.io/plugins/acl/) · [CoreDNS template](https://coredns.io/plugins/template/).
