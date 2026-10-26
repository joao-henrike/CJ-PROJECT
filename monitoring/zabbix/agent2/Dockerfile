FROM zabbix/zabbix-agent2:alpine-7.4.16

USER root
RUN apk add --no-cache python3
COPY loki_monitor.py /usr/local/bin/loki_monitor.py
COPY userparameter_loki.conf /etc/zabbix/zabbix_agent2.d/userparameter_loki.conf
RUN chmod 0555 /usr/local/bin/loki_monitor.py
USER 1997
