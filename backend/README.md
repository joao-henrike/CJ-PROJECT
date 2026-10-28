# Backend Python — Bloco 2 (primeiro teste)

API FastAPI nova, construída para o esquema MariaDB e as telas do projeto. Não utiliza o backend de exemplo.

**Neste bloco:** GET /health e POST /api/primeiro-acesso/identificacao. Apenas consultas; nenhuma alteração de dados.

## Kali Linux

Confirme que o container de testes já existente está rodando:

```bash
docker start banco_integrador_teste
cd ~/Projeto-Integrador-Banco-de-dados
git pull origin main
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

No arquivo .env, substitua DB_PASSWORD pela senha real do usuário backend_app. Ele precisa de SELECT no banco banco_integrador. Não versione o arquivo .env.

## Testar em outro terminal

```bash
curl -i http://127.0.0.1:8000/health
curl -i -X POST http://127.0.0.1:8000/api/primeiro-acesso/identificacao -H 'Content-Type: application/json' -d '{"cpf":"90000000001"}'
curl -i -X POST http://127.0.0.1:8000/api/primeiro-acesso/identificacao -H 'Content-Type: application/json' -d '{"cpf":"90000000099"}'
```

Esperado: 200 e database connected; 200 e {"status":"OK"} para CPF fictício existente; 404 para CPF inexistente. A API ainda não foi testada no Docker do usuário.

**Próximos blocos:** finalização do primeiro acesso, login, sessões e integração completa com as telas. Não abra HTML com file:// para testar chamadas relativas /api; será necessário servidor/proxy de mesma origem.

**Segurança:** CPFs usados aqui são artificiais de laboratório. Antes de uso real, evitar enumeração de CPF, limitar tentativas e proteger a API.
