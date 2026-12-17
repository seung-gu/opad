"""Move OPAD's users to WorkOS, and their articles, saved words and token usage to their WorkOS user id.

The API takes the user id from the WorkOS access token (`sub`), so data saved under an OPAD user id is
not found until it is moved. Run this once, right after deploying that API.

What it does, for each user in `users`:
1. Finds the WorkOS user with that email, or creates one with the user's name. It is created with the
   email unverified, as OPAD never checked it: WorkOS sends a code at the first sign-in
2. Rewrites `user_id` from the OPAD user id to the WorkOS user id in articles, saved words and token usage

`users` is only read. Drop it once the result is checked, then delete this script.
Running it again finds the same WorkOS users and has nothing left to rewrite.

Usage:
    PYTHONPATH=server uv run python scripts/migrate_users_to_workos.py --dry-run
    PYTHONPATH=server uv run python scripts/migrate_users_to_workos.py
WORKOS_API_KEY and MONGO_URL come from the environment.
"""

import argparse
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from adapter.outbound.mongodb.connection import (
    COLLECTION_NAME,
    DATABASE_NAME,
    SAVED_WORDS_COLLECTION_NAME,
    TOKEN_USAGE_COLLECTION_NAME,
    get_mongodb_client,
)

USERS_COLLECTION_NAME = "users"
DATA_COLLECTION_NAMES = (COLLECTION_NAME, SAVED_WORDS_COLLECTION_NAME, TOKEN_USAGE_COLLECTION_NAME)
WORKOS_USERS_URL = "https://api.workos.com/user_management/users"


def workos_user_id(workos: httpx.Client, email: str, name: str, dry_run: bool) -> str | None:
    """The id of the WorkOS user with this email, created first if there is none (None on a dry run)."""
    found = workos.get(WORKOS_USERS_URL, params={"email": email}).raise_for_status().json()["data"]
    if found:
        return found[0]["id"]
    if dry_run:
        return None
    created = workos.post(WORKOS_USERS_URL, json={"email": email, "name": name, "email_verified": False})
    return created.raise_for_status().json()["id"]


def migrate(db, workos: httpx.Client, dry_run: bool) -> None:
    for user in db[USERS_COLLECTION_NAME].find():
        workos_id = workos_user_id(workos, user["email"], user["name"], dry_run)
        counts = {name: db[name].count_documents({"user_id": user["_id"]}) for name in DATA_COLLECTION_NAMES}
        print(f"{user['email']}: {user['_id']} -> {workos_id or '(new WorkOS user)'} {counts}")
        if dry_run:
            continue
        for name in DATA_COLLECTION_NAMES:
            db[name].update_many({"user_id": user["_id"]}, {"$set": {"user_id": workos_id}})


def main() -> None:
    parser = argparse.ArgumentParser(description="Move OPAD's users and their data to WorkOS user ids")
    parser.add_argument("--dry-run", action="store_true", help="create and write nothing; show what would move")
    args = parser.parse_args()

    client = get_mongodb_client()
    if client is None:
        sys.exit("Could not connect to MongoDB (check MONGO_URL)")
    headers = {"Authorization": f"Bearer {os.environ['WORKOS_API_KEY']}"}
    with httpx.Client(headers=headers, timeout=30) as workos:
        migrate(client[DATABASE_NAME], workos, args.dry_run)


if __name__ == "__main__":
    main()
