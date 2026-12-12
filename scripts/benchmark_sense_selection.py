"""Benchmark: does the LLM pick the right dictionary sense for a word in a sentence?

The LLM picks down to a subsense (entry.sense.subsense). A vocabulary card is the entry, and each
place the word occurred keeps the meaning picked for its sentence. This script calls the real
dictionary API and the real LLM, the same way the dictionary lookup does, and checks how often
the sense (entry.sense) of the pick is the right one.

Each case names the right sense by its label and by part of its definition. The definition is
checked first: if the dictionary has changed and the label points elsewhere, the case says so.

Usage:
    PYTHONPATH=server uv run python scripts/benchmark_sense_selection.py
"""

import asyncio
from collections import Counter, defaultdict
from dataclasses import dataclass

from dotenv import load_dotenv

from adapter.outbound.free_dictionary.client import FreeDictionaryAdapter
from adapter.outbound.litellm import LiteLLMAdapter
from domain.model.vocabulary import Word, WordLookup
from services.sense_selection import select_meaning

# The model DictionaryService picks the sense with (full_llm_model)
MODEL = "openai/gpt-4.1-mini"


@dataclass(frozen=True)
class Case:
    language: str
    lemma: str
    word: str  # the form in the sentence, as the user clicked it
    sentence: str
    senses: tuple[str, ...]  # right senses (entry.sense); two when the dictionary's own senses overlap
    hint: str  # part of the first right sense's definition


def de(lemma: str, word: str, sentence: str, senses: tuple[str, ...], hint: str) -> Case:
    return Case("German", lemma, word, sentence, senses, hint)


def en(lemma: str, word: str, sentence: str, senses: tuple[str, ...], hint: str) -> Case:
    return Case("English", lemma, word, sentence, senses, hint)


CASES = [
    # Zug: train sits under "procession" as a subsense
    de("Zug", "Zug", "Der Zug fährt um acht Uhr ab.", ("0.0",), "procession"),
    de("Zug", "Zug", "Wir nehmen morgen den Zug nach Berlin.", ("0.0",), "procession"),
    de("Zug", "Zug", "Ein langer Zug von Demonstranten zog durch die Stadt.", ("0.0",), "procession"),
    de("Zug", "Zug", "Er nahm einen tiefen Zug von der Zigarette.", ("0.2",), "pull, yank"),
    de("Zug", "Zug", "Sie leerte das Glas in einem Zug.", ("0.2",), "pull, yank"),
    de("Zug", "Zug", "Mit diesem Zug setzte sie ihren Gegner schachmatt.", ("0.4",), "move, play"),
    de("Zug", "Zug", "Mach bitte das Fenster zu, es gibt einen unangenehmen Zug.", ("0.1",), "pull (force"),
    # Bank: bench and bank are two entries
    de("Bank", "Bank", "Wir saßen auf einer Bank im Park.", ("0.0",), "bench"),
    de("Bank", "Bank", "Die alte Frau ruhte sich auf der Bank aus.", ("0.0",), "bench"),
    de("Bank", "Bank", "Der Stürmer saß das ganze Spiel nur auf der Bank.", ("0.3",), "substitutes"),
    de("Bank", "Bank", "Ich muss noch Geld von der Bank abheben.", ("1.0",), "financial institution"),
    de("Bank", "Bank", "Die Bank hat ihm keinen Kredit gegeben.", ("1.0",), "financial institution"),
    # Schloss: lock and castle are senses of one entry
    de("Schloss", "Schloss", "Der Schlüssel steckt noch im Schloss.", ("0.0",), "lock, padlock"),
    de("Schloss", "Schloss", "Er hat ein neues Schloss für sein Fahrrad gekauft.", ("0.0",), "lock, padlock"),
    de("Schloss", "Schloss", "Der König wohnte in einem prächtigen Schloss.", ("0.2",), "castle"),
    de("Schloss", "Schloss", "Das Schloss Neuschwanstein zieht jedes Jahr viele Touristen an.", ("0.2",), "castle"),
    # Strom: the dictionary has two senses for electricity
    de("Strom", "Strom", "Der Rhein ist ein mächtiger Strom.", ("0.0",), "a large river"),
    de("Strom", "Strom", "Ein Strom von Menschen drängte aus dem Stadion.", ("0.1",), "stream; current"),
    de("Strom", "Strom", "Ohne Strom funktioniert der Kühlschrank nicht.", ("0.2", "0.3"), "electric current"),
    de(
        "Strom",
        "Strom",
        "Gestern Abend ist im ganzen Viertel der Strom ausgefallen.",
        ("0.2", "0.3"),
        "electric current",
    ),
    # Satz: eight senses, no subsenses
    de("Satz", "Satz", "Dieser Satz ist grammatisch falsch.", ("0.0",), "(grammar) sentence"),
    de("Satz", "Satz", "Bitte lies den ersten Satz laut vor.", ("0.0",), "(grammar) sentence"),
    de("Satz", "Satz", "Sie gewann den ersten Satz mit 6:3.", ("0.4",), "(tennis) set"),
    de("Satz", "Satz", "Der zweite Satz der Sinfonie ist sehr langsam.", ("0.3",), "(music) movement"),
    de("Satz", "Satz", "Mit einem Satz sprang die Katze auf den Tisch.", ("0.5",), "jump, leap"),
    # Blatt: newspaper has magazine and journal as subsenses
    de("Blatt", "Blatt", "Im Herbst fällt jedes Blatt vom Baum.", ("0.0",), "(botany) leaf"),
    de("Blatt", "Blatt", "Gib mir bitte ein leeres Blatt Papier.", ("0.1",), "sheet, piece of paper"),
    de("Blatt", "Blatt", "Das Blatt berichtete ausführlich über den Skandal.", ("0.3",), "paper, newspaper"),
    de("Blatt", "Blatt", "Er hatte ein schlechtes Blatt und stieg aus dem Spiel aus.", ("0.2",), "hand, cards"),
    # Stelle
    de("Stelle", "Stelle", "Sie hat eine neue Stelle bei einer Versicherung gefunden.", ("0.4",), "position, job"),
    de("Stelle", "Stellen", "Die Firma hat zwei neue Stellen ausgeschrieben.", ("0.4",), "position, job"),
    de("Stelle", "Stelle", "An dieser Stelle ist gestern der Unfall passiert.", ("0.0",), "location, spot"),
    de("Stelle", "Stelle", "Die spannendste Stelle im Film kommt erst am Ende.", ("0.1",), "spot, part, bit"),
    de("Stelle", "Stelle", "Im Rennen landete er an erster Stelle.", ("0.3",), "place, position"),
    # Absatz: paragraph and heel are subsenses of the same sense
    de("Absatz", "Absatz", "Lies bitte den zweiten Absatz noch einmal.", ("0.0",), "to interrupt"),
    de("Absatz", "Absatz", "Ihre neuen Schuhe haben einen hohen Absatz.", ("0.0",), "to interrupt"),
    de("Absatz", "Absatz", "Der Absatz von Elektroautos ist stark gestiegen.", ("0.1",), "to sell"),
    # Tor: the two gate senses overlap
    de("Tor", "Tor", "Das Brandenburger Tor ist das Wahrzeichen Berlins.", ("0.0",), "gate, archway"),
    de("Tor", "Tor", "Das Tor zum Garten war verschlossen.", ("0.1", "0.0"), "gate, door"),
    de("Tor", "Tor", "Der Ball flog am Torwart vorbei ins Tor.", ("0.3",), "goal, net"),
    de("Tor", "Tor", "Müller schoss in der letzten Minute das entscheidende Tor.", ("0.4",), "act of scoring"),
    de("Tor", "Tor", "Nur ein Tor glaubt solche Versprechen.", ("1.0",), "fool"),
    # Leiter: leader and conductor are subsenses of the same sense
    de("Leiter", "Leiter", "Er stieg auf die Leiter, um die Lampe zu wechseln.", ("0.0",), "ladder"),
    de("Leiter", "Leiter", "Der Leiter der Abteilung ist heute krank.", ("1.0",), "agent noun of leiten"),
    de("Leiter", "Leiter", "Kupfer ist ein guter Leiter für Strom.", ("1.0",), "agent noun of leiten"),
    # English: many entries, split by part of speech and origin, few subsenses
    en("bank", "bank", "I need to withdraw some money from the bank.", ("0.0",), "borrow money"),
    en("bank", "bank", "The bank approved her mortgage application.", ("0.0",), "borrow money"),
    en("bank", "bank", "We had a picnic on the bank of the river.", ("2.0",), "edge of river"),
    en("bank", "bank", "The children rolled down the grassy bank.", ("2.2",), "slope of earth"),
    en("bat", "bat", "A bat flew out of the cave at dusk.", ("0.0",), "flying mammal"),
    en("bat", "Bats", "Bats sleep upside down during the day.", ("0.0",), "flying mammal"),
    en("bat", "bat", "He swung the bat and hit a home run.", ("1.1",), "striking the ball"),
    en("bat", "bat", "The burglar threatened them with a baseball bat.", ("1.0",), "used as a weapon"),
    en("match", "match", "He lit the candle with a match.", ("2.0",), "small wooden stick"),
    en("match", "match", "Our team won the match 3-1.", ("0.0",), "contest or trial"),
    en("match", "match", "The tennis match lasted four hours.", ("0.0",), "contest or trial"),
]


def sense_of(label: str) -> str:
    """entry.sense of a label, e.g. '0.0' for '0.0.1'."""
    parts = label.split(".")
    return f"{parts[0]}.{parts[1]}"


def definition_of(found: Word | None, sense: str) -> str:
    if found is None:
        return ""
    entry, index = (int(part) for part in sense.split("."))
    if entry >= len(found.entries):
        return ""
    senses = found.entries[entry].senses
    if index >= len(senses):
        return ""
    return senses[index].definition


def has_one_meaning(found: Word) -> bool:
    senses = found.entries[0].senses
    return len(found.entries) == 1 and len(senses) == 1 and not senses[0].subsenses


@dataclass
class Result:
    case: Case
    label: str = ""
    definition: str = ""  # of what the LLM picked, as the occurrence keeps it
    fell_back: bool = False  # the LLM call failed and the default label was used
    dictionary_changed: bool = False

    @property
    def right(self) -> bool:
        return sense_of(self.label) in self.case.senses


async def run_case(case: Case, found: Word | None, llm) -> Result:
    if case.hint not in definition_of(found, case.senses[0]):
        return Result(case, dictionary_changed=True)

    index, stats = await select_meaning(case.sentence, case.word, found, llm, model=MODEL)
    label = f"{index.entry}.{index.sense}"
    if index.subsense is not None:
        label += f".{index.subsense}"
    # select_meaning gives no stats when it skips the LLM: one meaning only, or the call failed
    fell_back = stats is None and not has_one_meaning(found)
    meaning = WordLookup(word=found, index=index).meaning
    return Result(case, label, meaning.definition, fell_back)


def short(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    return text[: width - 1] + "…"


def report(results: list[Result]) -> None:
    for r in results:
        c = r.case
        if r.dictionary_changed:
            print(f"  ! {c.lemma:8} dictionary changed or unavailable: {c.senses[0]} does not have '{c.hint}'")
            continue
        mark = "✓" if r.right else "✗"
        expected = "/".join(c.senses)
        print(f"  {mark} {c.lemma:8} {expected:7} → {r.label:7} {short(r.definition, 45):45}  {short(c.sentence, 60)}")

    checked = [r for r in results if not r.dictionary_changed]
    print()
    for language in ("German", "English"):
        rows = [r for r in checked if r.case.language == language]
        if rows:
            right = sum(r.right for r in rows)
            print(f"Right sense, {language}: {right}/{len(rows)} ({right * 100 // len(rows)}%)")

    # Sentences meant for the same sense should get the same pick
    picks: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in checked:
        picks[(r.case.lemma, "/".join(r.case.senses))].append(sense_of(r.label))
    split = {key: Counter(senses) for key, senses in picks.items() if len(set(senses)) > 1}
    print(f"Same sense, different picks: {len(split)}")
    for (lemma, expected), counts in split.items():
        print(f"  {lemma} {expected}: " + ", ".join(f"{s} ×{n}" for s, n in counts.most_common()))

    print(f"LLM failed, default label used: {sum(r.fell_back for r in checked)}")
    print(f"Dictionary changed: {len(results) - len(checked)}")


async def main() -> None:
    load_dotenv()
    dictionary = FreeDictionaryAdapter()
    llm = LiteLLMAdapter()

    words: dict[tuple[str, str], Word | None] = {}
    results: list[Result] = []
    for case in CASES:
        key = (case.language, case.lemma)
        if key not in words:
            words[key] = await dictionary.fetch(case.lemma, case.language)
        results.append(await run_case(case, words[key], llm))

    report(results)


if __name__ == "__main__":
    asyncio.run(main())
