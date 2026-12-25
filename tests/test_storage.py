from pathlib import Path

import pytest

from app.storage.items import ItemStore, MetadataError, parse_meta_yaml, scan_items


def make_item(root: Path, slug: str, metadata: str, with_content: bool = True) -> Path:
    folder = root / slug
    folder.mkdir(parents=True)
    (folder / "meta.yml").write_text(metadata, encoding="utf-8")
    if with_content:
        (folder / "note.md").write_text("# Original content\n", encoding="utf-8")
    return folder


def test_scan_discovers_folder_items_and_uses_folder_name_as_id(tmp_path: Path):
    originals = tmp_path / "originals"
    originals.mkdir()
    make_item(
        originals,
        "first-note",
        """title: A mutable title
type: note
tags: [python, testing]
summary: A summary
author: Ada
archived: false
created_at: 2026-01-02
custom_field: retained
""",
    )
    make_item(originals, "second-note", "title: Second\n", with_content=False)
    (originals / "not-an-item").mkdir()
    (originals / "root-file.txt").write_text("ignored", encoding="utf-8")
    make_item(originals, ".hidden", "title: Hidden\n")

    items = scan_items(originals)

    assert [item.id for item in items] == ["first-note", "second-note"]
    assert items[0].slug == "first-note"
    assert items[0].title == "A mutable title"
    assert items[0].tags == ["python", "testing"]
    assert items[0].created_at == "2026-01-02"
    assert items[0].metadata["custom_field"] == "retained"
    assert items[0].path == originals / "first-note"


def test_missing_originals_directory_is_an_empty_collection(tmp_path: Path):
    assert ItemStore(tmp_path / "missing").list_items() == []


def test_meta_yaml_is_read_only_and_supports_empty_metadata(tmp_path: Path):
    meta_path = tmp_path / "meta.yml"
    meta_path.write_text("", encoding="utf-8")

    assert parse_meta_yaml(meta_path) == {}
    assert meta_path.read_text(encoding="utf-8") == ""


def test_invalid_metadata_has_a_useful_error(tmp_path: Path):
    meta_path = tmp_path / "meta.yml"
    meta_path.write_text("tags: not-a-list\n", encoding="utf-8")

    with pytest.raises(MetadataError, match="tags"):
        parse_meta_yaml(meta_path)


def test_invalid_yaml_has_a_useful_error(tmp_path: Path):
    meta_path = tmp_path / "meta.yml"
    meta_path.write_text("title: [unterminated\n", encoding="utf-8")

    with pytest.raises(MetadataError, match="Invalid YAML"):
        parse_meta_yaml(meta_path)
