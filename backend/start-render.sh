set -eu
python manage.py collectstatic --noinput --verbosity 0
python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 3 --timeout 100
