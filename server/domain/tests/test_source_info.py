"""Tests for the line that says where a published article came from."""

from domain.model.article import SourceInfo


def test_credit_links_the_name_and_adds_the_date_and_author():
    source = SourceInfo(
        title="Fahrräder kaputt",
        source_name="SWR",
        source_url="https://www.swr.de/a",
        publication_date="25. November 2026",
        author="Anna Weber",
    )

    assert source.credit() == "[SWR](https://www.swr.de/a) · 25. November 2026 · Anna Weber"


def test_credit_is_only_the_name_when_nothing_else_is_known():
    assert SourceInfo(title="Fahrräder kaputt", source_name="SWR").credit() == "SWR"
