#!/usr/bin/env bash
set -Eeuo pipefail

# Empty volumes use the image's normal initialization, including POSTGRES_PASSWORD_FILE.
if [[ -s "$PGDATA/PG_VERSION" ]]; then
    if [[ "$(id -u)" == 0 ]]; then
        exec gosu postgres bash "$0" "$@"
    fi
    source /usr/local/bin/docker-entrypoint.sh
    docker_setup_env
    docker_temp_server_start "$@"
    trap 'docker_temp_server_stop' EXIT
    # The temporary server accepts local Unix sockets only.
    docker_process_sql <<'SQL'
\getenv role_name POSTGRES_USER
\getenv new_password POSTGRES_PASSWORD
ALTER ROLE :"role_name" PASSWORD :'new_password';
SQL
    docker_temp_server_stop
    trap - EXIT
fi
exec /usr/local/bin/docker-entrypoint.sh "$@"
