#!/bin/sh
set -eu

# Apply migrations and initialize application roles before serving requests.
python - <<'PY'
from flasky import app
from flask_migrate import upgrade
from app.models import Role, User

with app.app_context():
    upgrade(directory='migrations')
    Role.insert_roles()
    User.add_self_follows()
PY

# Gunicorn stays in the foreground so the container receives its signals.
exec gunicorn --bind 0.0.0.0:5000 --access-logfile - --error-logfile - flasky:app
