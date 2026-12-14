"""Move the vocabulary cards (`vocabulary_cards`) and the places their words occurred
(`vocabulary_occurrences`) into saved words (`saved_words`): one document per place a word was saved.

Run it once, right after deploying the new API. The new API uses only `saved_words`, so the two old
collections are only read and left as they are. Drop them separately once the result is checked.

What it does:
1. Each occurrence becomes a saved word, keeping the occurrence's id: its card's user, language,
   lemma, entry, level and origin, with its own article, span, form, sentence and time
2. The occurrence's meaning is found in the entry: a sense, or a subsense with the sense it is under
   - On a card the LLM wrote, the entry holds the meaning of the first save only. An occurrence with
     other words for it gets the entry with its own meaning as the one sense, as its lookup gave it
   - A dictionary meaning that is not in the entry (the dictionary reworded it between two saves) is
     kept as the sense, and listed
3. A place (user, article, span) holds one saved word. Of the occurrences saved at the same place the
   newest is moved. A word saved at that place after the deploy is kept, and the occurrence skipped
4. Occurrences without a span id (saved before the words of an article had one) are moved as they are

Running it again writes the same saved words again: one deleted since the first run comes back.

Usage:
    PYTHONPATH=server uv run python scripts/migrate_saved_words.py --dry-run
    PYTHONPATH=server uv run python scripts/migrate_saved_words.py
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from adapter.outbound.mongodb.connection import DATABASE_NAME, get_mongodb_client
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from domain.model.vocabulary import SavedWord, group_cards

CARDS_COLLECTION_NAME = "vocabulary_cards"
OCCURRENCES_COLLECTION_NAME = "vocabulary_occurrences"


def find_sense(entry: dict, meaning: str) -> tuple[str, str | None] | None:
    """The sense and subsense with this definition: a sense alone, or a subsense with the sense it is under."""
    for sense in entry["senses"]:
        if sense["definition"] == meaning:
            return meaning, None
        for subsense in sense["subsenses"]:
            if subsense["definition"] == meaning:
                return sense["definition"], meaning
    return None


def migrate(db, dry_run: bool) -> None:
    repo = MongoVocabularyRepository(db)
    cards = {doc["_id"]: doc for doc in db[CARDS_COLLECTION_NAME].find()}
    occurrences = list(db[OCCURRENCES_COLLECTION_NAME].find().sort("created_at", 1))

    no_card = []
    reworded = []
    rewritten = 0
    without_span = []
    at_place: dict[tuple, SavedWord] = {}
    same_place = 0
    for occurrence in occurrences:
        card = cards.get(occurrence["card_id"])
        if card is None:
            no_card.append(occurrence["_id"])
            continue

        entry = card["entry"]
        meaning = occurrence["meaning"]
        found = find_sense(entry, meaning)
        if found is None:
            if card["origin"]["source"] == "llm":
                entry = {**entry, "senses": [{"definition": meaning}]}
                rewritten += 1
            else:
                reworded.append((card["lemma"], meaning))
            found = (meaning, None)

        word = SavedWord(
            id=occurrence["_id"],
            user_id=card["user_id"],
            language=card["language"],
            article_id=occurrence["article_id"],
            span_id=occurrence.get("span_id") or None,
            form=occurrence["form"],
            sentence=occurrence["sentence"],
            lemma=card["lemma"],
            entry=entry,
            sense=found[0],
            subsense=found[1],
            related_words=occurrence.get("related_words"),
            level=card.get("level"),
            origin=card["origin"],
            created_at=occurrence["created_at"],
        )
        if word.span_id is None:
            without_span.append(word)
            continue
        # Occurrences come oldest first, so the newest at a place is the one left
        place = (word.user_id, word.article_id, word.span_id)
        if place in at_place:
            same_place += 1
        at_place[place] = word

    # A word saved at the place after the deploy stays
    words = list(without_span)
    saved_since = 0
    for word in at_place.values():
        existing = repo.get_at(word.user_id, word.article_id, word.span_id)
        if existing and existing.id != word.id:
            saved_since += 1
            continue
        words.append(word)

    by_user: dict[str, list[SavedWord]] = {}
    for word in words:
        by_user.setdefault(word.user_id, []).append(word)
    cards_now = sum(len(group_cards(of_user)) for of_user in by_user.values())

    print(f"Read {CARDS_COLLECTION_NAME}: {len(cards)} cards, {OCCURRENCES_COLLECTION_NAME}: {len(occurrences)}")
    print(f"  without their card (not moved): {len(no_card)}")
    print(f"  older ones saved at the same place (not moved): {same_place}")
    print(f"  saved again at the place after the deploy (not moved): {saved_since}")
    print(f"  to move: {len(words)} (without a span id {len(without_span)})")
    print(f"  LLM meanings given their own entry: {rewritten}")
    print(f"  dictionary meanings that are not in the card's entry: {len(reworded)}")
    for lemma, meaning in sorted(set(reworded)):
        print(f"    {lemma}: {meaning[:80]}")
    print(f"  cards: {len(cards)} stored before, {cards_now} made of the saved words to move")

    if dry_run:
        print("\n--dry-run: nothing written")
        return

    for word in words:
        if not repo.save(word):
            sys.exit(f"Failed to move {word.id}. Running again carries on from there")
    if not repo.ensure_indexes():
        sys.exit("Failed to create the indexes: check that no place holds two saved words")

    moved = repo.words.count_documents({"_id": {"$in": [word.id for word in words]}})
    print(f"\nCheck: {len(words)} to move, {moved} of them found as saved words")
    print(f"  saved words in all: {repo.words.count_documents({})}")
    if moved != len(words):
        sys.exit("The counts do not match. The old collections are untouched: check, then run again")


def main() -> None:
    parser = argparse.ArgumentParser(description="Move the vocabulary cards and their occurrences into saved words")
    parser.add_argument("--dry-run", action="store_true", help="write nothing; show the counts")
    args = parser.parse_args()

    client = get_mongodb_client()
    if client is None:
        sys.exit("Could not connect to MongoDB (check MONGO_URL)")
    migrate(client[DATABASE_NAME], args.dry_run)


if __name__ == "__main__":
    main()
