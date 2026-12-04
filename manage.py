#!/usr/bin/env python3
"""Operator CLI: review key requests, issue and revoke API keys.

    python manage.py requests            # list pending key requests
    python manage.py issue EMAIL LABEL   # create a key (printed once)
    python manage.py keys                # list keys
    python manage.py revoke KEY_ID
"""

import sys

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import ApiKey, KeyRequest
from app.tokens import hash_key, new_api_key


def main():
    Base.metadata.create_all(engine)
    args = sys.argv[1:]
    cmd = args[0] if args else "help"
    with SessionLocal() as db:
        if cmd == "requests":
            rows = db.scalars(select(KeyRequest).order_by(KeyRequest.created_at)).all()
            for r in rows:
                print(f"[{r.id}] {r.created_at:%Y-%m-%d} {r.status:8} {r.email}\n    {r.use_case}")
            if not rows:
                print("No key requests.")
        elif cmd == "issue" and len(args) >= 3:
            email, label = args[1], " ".join(args[2:])
            key = new_api_key()
            db.add(ApiKey(key_hash=hash_key(key), email=email, label=label))
            for r in db.scalars(select(KeyRequest).where(KeyRequest.email == email)):
                r.status = "approved"
            db.commit()
            print(f"API key for {email} ({label}) — shown once, store it now:\n\n  {key}\n")
        elif cmd == "keys":
            for k in db.scalars(select(ApiKey).order_by(ApiKey.id)):
                state = "active" if k.active else "revoked"
                print(f"[{k.id}] {state:8} {k.email}  {k.label}")
        elif cmd == "revoke" and len(args) == 2:
            k = db.get(ApiKey, int(args[1]))
            if k is None:
                sys.exit("No such key.")
            k.active = False
            db.commit()
            print(f"Revoked key {k.id} ({k.email}).")
        else:
            print(__doc__)


if __name__ == "__main__":
    main()
