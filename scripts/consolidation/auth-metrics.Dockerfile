# Local patch derived from the exact already-running auth image; no pip or downloads.
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
COPY --chown=0:0 --chmod=0444 auth_service/metrics.py /app/auth_service/metrics.py
