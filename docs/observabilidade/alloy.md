# Alloy collection via Docker json-file logs

The Linux Docker Compose deployment keeps the `json-file` logging driver with rotation and mounts Docker's container log directory read-only into Grafana Alloy. Alloy reads the files with `loki.source.file` and `stage.docker`, attaching container names discovered from Docker metadata. This avoids depending on the Docker Logs API streaming behavior for ongoing entries.

The default Docker data-root location is `/var/lib/docker/containers`. If `docker info --format '{{.DockerRootDir}}'` shows another location, set `DOCKER_CONTAINER_LOGS_DIR=/path/to/docker-root/containers` in `infra/.env` before starting Compose. This deployment mode is for rootful Docker Engine on Linux; Docker Desktop and rootless Docker may require separate configuration. The bind mount is read-only, and the Docker socket remains a privileged host interface requiring trusted operators.

Smoke test: `bash scripts/test-network.sh` emits a random non-sensitive HTTP request marker via the firewall, verifies it in Docker logs, and searches Loki. Do not remove the ingestion assertion; it catches failures that simple readiness checks miss.

## Descoberta contínua e escopo dos logs

A coleta agora usa `file_match` no caminho `/var/lib/docker/containers/*/*-json.log` e acompanha arquivos novos sem depender da descoberta de containers pela API. Os overlays de segurança e HTTPS configuram o driver `json-file` com os metadados `com.docker.compose.project` e `com.docker.compose.service` via `logging.options.labels`. O Alloy interpreta os campos `attrs`, inclui o projeto/serviço como labels e **descarta mensagens sem projeto Compose**, evitando ingerir logs de outros containers não gerenciados por Compose no mesmo host. Os arquivos são montados somente para leitura, e o mount de `/var/run/docker.sock` foi removido do Alloy por não ser mais necessário. O filtro cobre projetos Compose no host; para isolar apenas uma implantação, use um Docker Engine dedicado ou filtre explicitamente pelo nome completo do projeto. Reinicie os containers sob o overlay para aplicar as novas opções do driver de log.
