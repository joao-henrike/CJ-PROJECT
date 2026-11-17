# syntax=docker/dockerfile:1
#
# Contexto de build: apps/backend (a lib compartilhada aurora_common fica fora da pasta do servico).
#   docker build -f payments-service/Dockerfile -t banco-aurora-payments-service apps/backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app \
    PORT=3000

WORKDIR /app

# Dependencias primeiro: a camada so e refeita quando o requirements.txt muda.
COPY payments-service/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY --chown=0:0 common/aurora_common ./aurora_common
COPY --chown=0:0 payments-service/payments_service ./payments_service

# Normalize source permissions independent of host umask/extraction mode.
# Root owns the code; unprivileged runtime can read/traverse, never modify it.
RUN chmod -R u=rwX,go=rX /app/aurora_common /app/payments_service

# Sem privilegios de root (a imagem Node original rodava como root).
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER app

EXPOSE 3000

# 1 worker por contêiner: a escala é por réplica (compose/Kubernetes), como no Node.
CMD ["python", "-m", "payments_service"]
