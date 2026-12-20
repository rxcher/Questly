#!/bin/sh
set -eu
python manage.py migrate --noinput
python manage.py collectstatic --noinput --verbosity 0
python manage.py cleanup_demo
exec gunicorn questly.wsgi:application --bind 0.0.0.0:8000 --no-control-socket --workers 2 --threads 3 --access-logfile -
