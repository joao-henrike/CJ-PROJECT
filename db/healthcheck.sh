#!/bin/sh
# Validate runtime authentication AND foundational tables; SELECT 1 alone can pass a partial init.
set -eu
: "${DB_APP_PASSWORD:?DB_APP_PASSWORD não definido}"
: "${MARIADB_DATABASE:?MARIADB_DATABASE não definido}"
result="$(MYSQL_PWD="$DB_APP_PASSWORD" mariadb --protocol=TCP -h 127.0.0.1 -u bank_app -D "$MARIADB_DATABASE" -N -e 'SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name IN ("customers","users","accounts","transactions","pix_keys","payment_cards","account_preferences","account_security_settings","auth_sessions","auth_access_events","phone_verification_challenges","scheduled_transfers")')"
[ "$result" = "12" ]
