"""Move the title of articles published before `title` existed out of their text (`# Title`) into `title`.

Run it once, right after deploying the API that takes a title. The API before it does not show `title`,
so a title moved earlier would be seen nowhere.

What it does, for each published article (start "publish") without a title:
1. Reads the `# ` heading the text starts with, below the source line when there is one. An article
   whose text starts with something else is listed and left as it is
2. Sets it as `title` and takes it out of `content`
3. An article with saved words keeps its content: a saved word is found by its place in the text
   (`span_id`), and taking a line out would move every place after it. Its page shows the title twice

Articles the crew generated are not touched. Running it again skips the articles that have a title.

Usage:
    PYTHONPATH=server uv run python scripts/move_titles_out_of_content.py --dry-run
    PYTHONPATH=server uv run python scripts/move_titles_out_of_content.py
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from adapter.outbound.mongodb.connection import (
    COLLECTION_NAME,
    DATABASE_NAME,
    SAVED_WORDS_COLLECTION_NAME,
    get_mongodb_client,
)
from domain.model.article import SourceInfo


def split_title(content: str, source: SourceInfo | None) -> tuple[str, str] | None:
    """The title the text starts with, and the content without it. None when it starts with something else."""
    credit = f"{source.credit()}\n\n" if source else ""
    if not content.startswith(credit):
        return None
    heading, _, text = content[len(credit) :].lstrip().partition("\n")
    title = heading.removeprefix("# ").strip()
    if not heading.startswith("# ") or not title:
        return None
    return title, credit + text.lstrip("\n")


def move(db, dry_run: bool) -> None:
    articles = db[COLLECTION_NAME]
    without_title = []
    moved = 0
    kept = 0
    # None matches both an empty title and a document without the field
    for doc in list(articles.find({"inputs.start": "publish", "title": None})):
        source = SourceInfo(**doc["source"]) if doc.get("source") else None
        found = split_title(doc.get("content") or "", source)
        if found is None:
            without_title.append(doc["_id"])
            continue

        title, content = found
        update = {"title": title}
        if db[SAVED_WORDS_COLLECTION_NAME].find_one({"article_id": doc["_id"]}):
            kept += 1
            print(f"  title only (has saved words): {doc['_id']}  {title}")
        else:
            update["content"] = content
            moved += 1
            print(f"  moved: {doc['_id']}  {title}")
        if not dry_run:
            articles.update_one({"_id": doc["_id"]}, {"$set": update})

    print(f"\nTitle moved out of the text: {moved}")
    print(f"Title set, text kept: {kept}")
    print(f"Text does not start with a title (left as it is): {len(without_title)}")
    for article_id in without_title:
        print(f"  {article_id}")
    if dry_run:
        print("\n--dry-run: nothing written")


def main() -> None:
    parser = argparse.ArgumentParser(description="Move the titles of published articles out of their text")
    parser.add_argument("--dry-run", action="store_true", help="write nothing; show what would change")
    args = parser.parse_args()

    client = get_mongodb_client()
    if client is None:
        sys.exit("Could not connect to MongoDB (check MONGO_URL)")
    move(client[DATABASE_NAME], args.dry_run)


if __name__ == "__main__":
    main()
