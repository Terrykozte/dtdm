#!/bin/sh
# Sync appuser password with DB_PASSWORD from .env when initialized in production mode
set -eu
if [ -n "${DB_PASSWORD:-}" ] && [ "${DB_PASSWORD}" != "apppass" ]; then
  mariadb -uroot -p"${MARIADB_ROOT_PASSWORD}" <<-EOSQL
    ALTER USER IF EXISTS 'appuser'@'%' IDENTIFIED BY '${DB_PASSWORD}';
    FLUSH PRIVILEGES;
EOSQL
fi
