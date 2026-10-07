#!/bin/sh
# Roda a suite completa do backend, servico por servico (cada um tem seu pacote `tests`).
#
# Sem as variaveis DB_* os testes de integracao sao PULADOS (os unitarios sempre rodam).
# Exige: pip install -r requirements-test.txt
set -eu
cd "$(dirname "$0")"

echo "==> common (lib compartilhada: testes unitarios)"
(cd common && PYTHONPATH=. python -m pytest tests -q)

for service in auth-service accounts-api payments-service; do
  echo "==> $service"
  (cd "$service" && python -m pytest -q)
done
