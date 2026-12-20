"""Create persistent credentials once, before PostgreSQL and Django start."""
import os
from pathlib import Path
from secrets import token_hex

for name in ("admin_password", "db_password", "django_key"):
    file = Path("/keys") / name
    if not file.exists():
        temporary = file.with_suffix(".tmp")
        temporary.write_text(token_hex(48), encoding="ascii")
        temporary.chmod(0o444)
        temporary.replace(file)

# postgres:17-alpine runs initdb with UID 70. Gunicorn uses UID 10001.

for filename, uid in (('admin_password', 70), ('django_key', 10001)):
    path = Path('/keys') / filename
    os.chown(path, uid, uid)
    path.chmod(0o400)
