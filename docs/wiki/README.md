# Wiki do CJ BANK — geração e publicação

[Projeto](../../README.md) · [Documentação](../README.md) · [Wiki nativa](https://github.com/joao-henrike/CJ-PROJECT/wiki)

A Wiki nativa é um repositório Git separado. A fonte de verdade continua na main: o gerador converte os manuais versionados em páginas navegáveis, acrescenta Home, sidebar, footer, atlas SVG e links de origem por SHA. Não copie segredos, volumes ou dados de runtime.

## Primeira publicação

1. Na interface [New Page](https://github.com/joao-henrike/CJ-PROJECT/wiki/_new), crie uma página chamada Home com o texto provisório CJ BANK e clique em Save Page. Essa ação inicial é necessária se a Wiki ainda não existir.
2. Na raiz do clone do projeto, com acesso Git autorizado e identidade de commit configurada:

~~~bash
git pull --ff-only origin main
python3 scripts/generate-wiki.py --check
python3 scripts/generate-wiki.py --publish --replace-home
~~~

O parâmetro replace-home permite substituir somente uma Home inicial não gerenciada. Se a Wiki já tiver uma Home escrita à mão, exporte primeiro, revise e faça backup antes de permitir a substituição. Outras páginas existentes não são sobrescritas, e páginas geradas alteradas manualmente causam uma interrupção explícita. O histórico Git da Wiki é mantido; nenhum force push é usado.

## Diagnóstico de Repository not found

O script usa HTTPS ou SSH conforme o formato do origin do clone local (sem copiar credenciais do URL). O modo também pode ser selecionado explicitamente.

- Confirme que Home foi salva em [Wiki](https://github.com/joao-henrike/CJ-PROJECT/wiki).
- Em repositórios privados, a Wiki exige um plano GitHub com suporte ao recurso (Pro, Team ou Enterprise).
- Se o Git principal usa SSH e a chave já está autorizada, verifique:

~~~bash
git ls-remote git@github.com:joao-henrike/CJ-PROJECT.wiki.git
python3 scripts/generate-wiki.py --publish --replace-home --transport ssh
~~~

- Se usa HTTPS e GitHub CLI já instalada, autentique a conta correta e configure o helper oficial:

~~~bash
gh auth status
gh auth setup-git
git ls-remote https://github.com/joao-henrike/CJ-PROJECT.wiki.git
python3 scripts/generate-wiki.py --publish --replace-home --transport https
~~~

Se não houver sessão válida, execute gh auth login antes de gh auth setup-git. Não compartilhe tokens nem chaves. Caso a Home esteja salva e ambos os transportes autorizados falhem, verifique o plano e as permissões da conta. Não é necessário tornar o repositório público.

## Gerar sem publicar

~~~bash
python3 scripts/generate-wiki.py --output /tmp/cjbank-wiki-preview
~~~

O diretório deve estar vazio. Revise Home.md, _Sidebar.md, _Footer.md, documentos e imagens. O comando não lê .env nem volumes: somente arquivos versionados no HEAD atual.

## Atualizações posteriores

~~~bash
git pull --ff-only origin main
python3 scripts/generate-wiki.py --check
python3 scripts/generate-wiki.py --publish
~~~

Edite os manuais de origem, não as páginas geradas da Wiki. O manifest rastreia hashes para detectar edições manuais e páginas obsoletas. A visibilidade do repositório não é alterada. A CI somente valida a geração; não publica automaticamente. Para autenticação, utilize as credenciais Git já autorizadas, sem gravar tokens no repositório.

## Escopo

Documentos atuais das 15 áreas, catálogo de dashboards, runbooks e playbooks, inventário de arquivos e diagramas. Registros históricos extensos são referenciados por links fixos, evitando misturar instruções obsoletas com o manual vigente.

[Documentação oficial do GitHub sobre Wikis](https://docs.github.com/pt/communities/documenting-your-project-with-wikis/adding-or-editing-wiki-pages).
