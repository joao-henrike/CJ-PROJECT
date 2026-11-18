FROM python:3.12-alpine
WORKDIR /app
COPY --chown=0:0 --chmod=0444 scripts/serve-public-showcase.py /app/scripts/serve-public-showcase.py
COPY --chown=0:0 --chmod=0444 public-showcase/index.html /app/public-showcase/index.html
COPY --chown=0:0 --chmod=0444 assets/readme/cj-bank-master.svg /app/assets/readme/cj-bank-master.svg
COPY --chown=0:0 --chmod=0444 assets/readme/architecture.svg /app/assets/readme/architecture.svg
RUN chmod 0755 /app /app/scripts /app/public-showcase /app/assets /app/assets/readme
USER 10001:10001
CMD ["python", "-B", "/app/scripts/serve-public-showcase.py", "--container", "--port", "8080"]
