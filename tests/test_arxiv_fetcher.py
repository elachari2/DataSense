"""Tests for scripts/00_fetch_arxiv_sample.py (Atom XML parsing, deduplication, resume)."""

from __future__ import annotations

import importlib
import json

import pytest


SAMPLE_ATOM_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2005.12345v2</id>
    <updated>2021-01-15T12:00:00Z</updated>
    <published>2020-05-25T09:30:00Z</published>
    <title>  Attention Is All
      You Need Again  </title>
    <summary>  We study transformer   architectures for NLP.  </summary>
    <author><name>Alice Researcher</name></author>
    <author><name>Bob Scientist</name></author>
    <arxiv:doi>10.1000/test-doi</arxiv:doi>
    <arxiv:comment>12 pages, 4 figures</arxiv:comment>
    <arxiv:journal_ref>NeurIPS 2020</arxiv:journal_ref>
    <arxiv:primary_category term="cs.CL"/>
    <category term="cs.CL"/>
    <category term="cs.AI"/>
    <category term="cs.LG"/>
  </entry>
</feed>
"""

EMPTY_ATOM_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"></feed>
"""


def test_parse_atom_feed_normalizes_and_preserves_multi_categories():
    fetcher_mod = importlib.import_module("scripts.00_fetch_arxiv_sample")
    records = fetcher_mod.parse_atom_feed(SAMPLE_ATOM_XML)

    assert len(records) == 1
    rec = records[0]
    assert rec["id"] == "2005.12345"
    assert rec["title"] == "Attention Is All You Need Again"
    assert rec["abstract"] == "We study transformer architectures for NLP."
    assert rec["categories"] == "cs.CL cs.AI cs.LG"
    assert rec["update_date"] == "2021-01-15"
    assert rec["doi"] == "10.1000/test-doi"
    assert rec["journal-ref"] == "NeurIPS 2020"
    assert len(rec["versions"]) == 2
    assert rec["authors_parsed"][0] == ["Researcher", "Alice", ""]


def test_fetch_arxiv_sample_deduplicates_and_resumes(tmp_path):
    fetcher_mod = importlib.import_module("scripts.00_fetch_arxiv_sample")
    output_path = tmp_path / "arxiv.json"
    state_path = tmp_path / "state.json"
    manifest_path = tmp_path / "manifest.json"

    calls = []

    def fake_fetch(query: str, start: int, max_results: int) -> bytes:
        calls.append((query, start, max_results))
        if "cs.AI" in query:
            return SAMPLE_ATOM_XML
        return EMPTY_ATOM_XML

    manifest = fetcher_mod.fetch_arxiv_sample(
        categories=("cs.AI", "cs.LG"),
        years=(2020,),
        max_per_slice=10,
        delay_seconds=0.0,
        output_path=output_path,
        state_path=state_path,
        manifest_path=manifest_path,
        fetcher=fake_fetch,
    )

    assert manifest["total_records"] == 1
    assert output_path.is_file()
    lines = output_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["id"] == "2005.12345"

    # Second run with completed state should make zero new API calls.
    calls.clear()
    manifest_resumed = fetcher_mod.fetch_arxiv_sample(
        categories=("cs.AI", "cs.LG"),
        years=(2020,),
        max_per_slice=10,
        delay_seconds=0.0,
        output_path=output_path,
        state_path=state_path,
        manifest_path=manifest_path,
        fetcher=fake_fetch,
    )
    assert calls == []
    assert manifest_resumed["total_records"] == 1
