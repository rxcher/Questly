#!/bin/sh
set -eu
# Only generated hexadecimal values are used here. CREATEDB is for pytest.
psql -v ON_ERROR_STOP=1 --username postgres --dbname questly <<SQL
CREATE ROLE questly LOGIN CREATEDB PASSWORD '$(cat /keys/db_password)';
ALTER DATABASE questly OWNER TO questly;
SQL
