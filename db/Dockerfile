FROM mariadb:11.4
# Root-owned, readable to the mysql user irrespective of host umask.
COPY --chown=0:0 --chmod=0444 mariadb/001_schema.sql mariadb/002_app_role.sh mariadb/003_zabbix_monitor.sh mariadb/004_staff_admin.sql mariadb/005_email_signup.sql mariadb/006_performance_indexes.sql /docker-entrypoint-initdb.d/
COPY --chown=0:0 --chmod=0444 healthcheck.sh /usr/local/bin/db-healthcheck.sh
RUN chmod 0755 /docker-entrypoint-initdb.d
