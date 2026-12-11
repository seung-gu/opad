"""Move the saved words from `vocabularies`, one document holding everything, into cards
(`vocabulary_cards`) and the places the words occurred (`vocabulary_occurrences`).

Run it after deploying the new API. The new API uses only the new collections, so `vocabularies` is
only read and left as it is. Drop it separately once the result is checked.

What it does:
1. Fetches the dictionary's Word once per (lemma, language) to move. The dictionary API takes up to
   1,000 requests an hour per IP (then 429). If the dictionary fails on any word for a reason other
   than 404, it stops before writing anything, so that a passing failure does not become pending cards
2. An old document's definition is that of the sense or subsense the LLM picked. The entry holding it
   is the card, and the document becomes an occurrence on that card, keeping the document's id
   - The old popup kept the definition in a button attribute (`data-definition="..."`) without
     escaping `"`, so definitions were saved cut at their first `"`. With no exact match, the part of
     the dictionary's definition before its first `"` is matched, and the occurrence gets the whole one
   - With no match at all, the entry is made of the old definition (one sense) and the old grammar,
     with origin llm, pending (to be picked from the dictionary again later)
   - A card's level is that of the first (oldest) document put on it
3. Skips documents already moved (an occurrence with the same id). When an occurrence from the same
   article with the same meaning was saved after the deploy, that one is kept and the document skipped

Running it again gives the same result.

Usage:
    PYTHONPATH=server uv run python scripts/migrate_vocabulary_collections.py --dry-run
    PYTHONPATH=server uv run python scripts/migrate_vocabulary_collections.py
"""

import argparse
import asyncio
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from adapter.outbound.free_dictionary.client import (
    API_TIMEOUT_SECONDS,
    FREE_DICTIONARY_API_BASE_URL,
    FreeDictionaryAdapter,
)
from adapter.outbound.free_dictionary.dto import ApiResponse, to_word
from adapter.outbound.mongodb.connection import DATABASE_NAME, OCCURRENCES_COLLECTION_NAME, get_mongodb_client
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from domain.model.language import get_language
from domain.model.vocabulary import Entry, Form, Occurrence, Origin, Sense, VocabularyCard, Word

LEGACY_COLLECTION_NAME = "vocabularies"


async def fetch_words(pairs: set[tuple[str, str]]) -> dict[tuple[str, str], Word | None]:
    """The dictionary's Word for each (lemma, language): None when the dictionary does not have it.

    Stops if the dictionary fails on any word for a reason other than 404 (429, a timeout, ...).
    """
    dictionary = FreeDictionaryAdapter()
    words = {}
    failed = []
    print(f"Looking up {len(pairs)} words in the dictionary (up to 1,000 requests an hour per IP)")
    for i, (lemma, language) in enumerate(sorted(pairs), 1):
        found = await dictionary.fetch(lemma, language)
        if found is None and not await not_in_dictionary(lemma, language):
            failed.append((lemma, language))
        words[(lemma, language)] = found
        print(f"\rLooked up {i}/{len(pairs)}", end="", flush=True)
    print()
    if failed:
        for lemma, language in failed:
            print(f"    {language} {lemma}")
        sys.exit(
            f"Words the dictionary did not answer for: {len(failed)}. Nothing was written. "
            "Run again once the limit resets (on the hour, UTC)"
        )
    return words


async def not_in_dictionary(lemma: str, language: str) -> bool:
    """Whether the dictionary really does not have the word: a 404, or a 200 with no entry that has a
    sense. Not a 429, a 5xx, a timeout or a response that does not read.

    The adapter returns None for every failure, so the response is checked here once more, at the
    same URL the adapter builds.
    """
    lang = get_language(language)
    if lang is None:
        return True
    url = f"{FREE_DICTIONARY_API_BASE_URL}/{lang.code}/{quote(lang.strip_reflexive(lemma), safe='')}"
    try:
        async with httpx.AsyncClient(timeout=API_TIMEOUT_SECONDS) as client:
            response = await client.get(url)
    except httpx.HTTPError:
        return False
    if response.status_code == 404:
        return True
    if response.status_code != 200:
        return False
    try:
        word = to_word(ApiResponse.model_validate(response.json()), lemma, lang)
    except ValueError:  # not JSON, or not the dictionary's shape
        return False
    return not word.entries


def find_meaning(found: Word | None, definition: str) -> tuple[Entry, str] | None:
    """The entry holding the old definition as a sense or subsense, and the meaning for the occurrence.

    An old definition saved cut at a `"` is matched against the dictionary's definition up to its first
    `"`, and the meaning is then the dictionary's whole definition.
    """
    if found is None:
        return None
    cut_off = None
    for entry in found.entries:
        for sense in entry.senses:
            meanings = [sense.definition] + [sub.definition for sub in sense.subsenses]
            for meaning in meanings:
                if meaning == definition:
                    return entry, meaning
                if cut_off is None and definition and '"' in meaning and meaning.split('"', 1)[0] == definition:
                    cut_off = (entry, meaning)
    return cut_off


def pending_entry(doc: dict) -> Entry:
    """The entry of an old document the dictionary has no match for: its definition and grammar."""
    lang = get_language(doc["language"])
    genders = ()
    forms = []
    if lang:
        gender = lang.gender(doc.get("gender"))
        if gender:
            genders = (gender,)
        conjugations = doc.get("conjugations") or {}
        for name in lang.forms:
            if conjugations.get(name):
                forms.append(Form(name=name, text=conjugations[name]))
    sense = Sense(definition=doc["definition"], examples=tuple(doc.get("examples") or ()))
    return Entry(
        pos=doc.get("pos"),
        genders=genders,
        phonetics=doc.get("phonetics"),
        forms=tuple(forms),
        senses=(sense,),
    )


def migrate(db, dry_run: bool) -> None:
    repo = MongoVocabularyRepository(db)
    if not dry_run and not repo.ensure_indexes():
        sys.exit("Could not create the indexes")

    # Oldest first: a card keeps the level of the document that creates it
    docs = list(db[LEGACY_COLLECTION_NAME].find().sort("created_at", 1))
    no_user = [d for d in docs if not d.get("user_id")]
    old = [d for d in docs if d.get("user_id")]
    done = set(db[OCCURRENCES_COLLECTION_NAME].distinct("_id", {"_id": {"$in": [d["_id"] for d in old]}}))
    todo = [d for d in old if d["_id"] not in done]

    words = asyncio.run(fetch_words({(d["lemma"], d["language"]) for d in todo}))
    not_found = sorted(pair for pair, found in words.items() if not found)

    matched = 0
    pending: list[tuple[str, str]] = []
    duplicates = 0
    for doc in todo:
        found = words[(doc["lemma"], doc["language"])]
        match = find_meaning(found, doc["definition"])
        if match:
            entry, meaning = match
            origin = found.origin
            matched += 1
        else:
            entry = pending_entry(doc)
            meaning = doc["definition"]
            origin = Origin(source="llm", pending=True)
            pending.append((doc["lemma"], doc["definition"]))
        if dry_run:
            continue

        card = None
        for existing in repo.find_by_lemma(doc["user_id"], doc["language"], doc["lemma"]):
            if existing.matches(entry, origin):
                card = existing
                break
        if card is None:
            card = VocabularyCard(
                user_id=doc["user_id"],
                language=doc["language"],
                lemma=doc["lemma"],
                entry=entry,
                level=doc.get("level"),
                origin=origin,
            )

        # Keep an occurrence saved after the deploy from the same article with the same meaning
        # (on an LLM card, any meaning)
        if card.find_occurrence(doc["article_id"], meaning):
            duplicates += 1
            continue

        card.add(
            Occurrence(
                id=doc["_id"],
                article_id=doc["article_id"],
                form=doc["word"],
                sentence=doc["sentence"],
                meaning=meaning,
                related_words=doc.get("related_words") or None,
                span_id=doc.get("span_id"),
                created_at=doc["created_at"],
            )
        )
        if not repo.save(card):
            sys.exit(f"Failed to move {doc['_id']}. Running again carries on from there")

    print(f"\nRead {LEGACY_COLLECTION_NAME}: {len(docs)} documents")
    print(f"  without a user (not moved): {len(no_user)}")
    print(f"  already moved (skipped): {len(done)}")
    print(f"  to move: {len(todo)} (entry found in the dictionary {matched}, pending {len(pending)})")
    print(f"  (lemma, language) the dictionary has nothing for: {len(not_found)}")
    for lemma, language in not_found:
        print(f"    {language} {lemma}")
    if pending:
        print("  meanings left pending:")
        for lemma, definition in sorted(set(pending)):
            print(f"    {lemma}: {definition[:80]}")

    if dry_run:
        print("\n--dry-run: nothing written")
        return

    print(f"  skipped, saved again after the deploy (same article, same meaning): {duplicates}")
    expected = len(todo) - duplicates
    moved = db[OCCURRENCES_COLLECTION_NAME].count_documents({"_id": {"$in": [d["_id"] for d in todo]}})
    print(f"\nCheck: {expected} documents to move, {moved} of them found as occurrences")
    print(f"  cards {repo.cards.count_documents({})}, occurrences {repo.occurrences.count_documents({})}")
    if moved != expected:
        sys.exit(f"The counts do not match. {LEGACY_COLLECTION_NAME} is untouched: check, then run again")


def main() -> None:
    parser = argparse.ArgumentParser(description="Move the saved words into vocabulary cards and their occurrences")
    parser.add_argument(
        "--dry-run", action="store_true", help="write nothing; show the counts and the meanings not found"
    )
    args = parser.parse_args()

    client = get_mongodb_client()
    if client is None:
        sys.exit("Could not connect to MongoDB (check MONGO_URL)")
    migrate(client[DATABASE_NAME], args.dry_run)


if __name__ == "__main__":
    main()
