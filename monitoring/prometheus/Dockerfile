FROM prom/prometheus:v3.13.5
# Public, versioned configuration only. Inherit the upstream unprivileged user.
COPY --chown=0:0 --chmod=0444 prometheus.yml /etc/prometheus/prometheus.yml
COPY --chown=0:0 --chmod=0444 alert-rules.yml /etc/prometheus/alert-rules.yml
COPY --chown=0:0 --chmod=0444 freshness-rules.yml /etc/prometheus/freshness-rules.yml
