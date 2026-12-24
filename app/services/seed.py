"""Demo users and sample documents so a fresh clone runs immediately."""

import os

from app.domain.models import User
from app.services.auth import hash_password
from app.services.ingestion import ingest

DEMO_USERS = [
    ("admin", "admin123", "admin", ["hr", "engineering"]),
    ("hr.user", "hr12345", "user", ["hr"]),
    ("eng.user", "eng12345", "user", ["engineering"]),
]

SAMPLE_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "sample_data",
)


def seed_demo(repository, embedder, settings) -> None:
    for username, password, role, departments in DEMO_USERS:
        if repository.get_user(username) is None:
            repository.add_user(
                User(username=username, password_hash=hash_password(password),
                     role=role, departments=departments)
            )
    if repository.count_chunks() > 0:
        return
    for department in ("hr", "engineering"):
        folder = os.path.join(SAMPLE_ROOT, department)
        if not os.path.isdir(folder):
            continue
        for filename in sorted(os.listdir(folder)):
            path = os.path.join(folder, filename)
            with open(path, "rb") as handle:
                ingest(
                    repository, embedder, settings,
                    filename=filename, content=handle.read(),
                    department=department, owner="admin",
                )
