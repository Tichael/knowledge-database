"""Read-only discovery of folder-per-item knowledge items."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import yaml


class MetadataError(ValueError):
    """Raised when an item's metadata cannot be interpreted."""


def _json_safe(value: Any) -> Any:
    """Convert YAML values that are not directly JSON serializable."""

    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def parse_meta_yaml(path: str | Path) -> dict[str, Any]:
    """Parse an item's ``meta.yml`` without modifying the original file."""

    meta_path = Path(path)
    try:
        with meta_path.open(encoding="utf-8") as stream:
            value = yaml.safe_load(stream)
    except yaml.YAMLError as exc:
        raise MetadataError(f"Invalid YAML in {meta_path}: {exc}") from exc

    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise MetadataError(f"Metadata in {meta_path} must be a mapping")

    metadata = _json_safe(value)
    _validate_metadata(metadata, meta_path)
    return metadata


def _validate_metadata(metadata: dict[str, Any], path: Path) -> None:
    """Validate the small set of fields consumed by the walking skeleton."""

    for key in ("title", "type", "summary", "author", "created_at", "updated_at"):
        value = metadata.get(key)
        if value is not None and not isinstance(value, str):
            raise MetadataError(f"{key} in {path} must be a string or null")

    tags = metadata.get("tags", [])
    if tags is None:
        tags = []
    if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
        raise MetadataError(f"tags in {path} must be a list of strings")

    archived = metadata.get("archived", False)
    if archived is not None and not isinstance(archived, bool):
        raise MetadataError(f"archived in {path} must be a boolean or null")


@dataclass(frozen=True)
class Item:
    """A discovered item; the folder name is its immutable identity."""

    id: str
    path: Path
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def slug(self) -> str:
        return self.id

    @property
    def title(self) -> str | None:
        return self.metadata.get("title")

    @property
    def type(self) -> str | None:
        return self.metadata.get("type")

    @property
    def tags(self) -> list[str]:
        return list(self.metadata.get("tags") or [])

    @property
    def summary(self) -> str | None:
        return self.metadata.get("summary")

    @property
    def author(self) -> str | None:
        return self.metadata.get("author")

    @property
    def archived(self) -> bool:
        return bool(self.metadata.get("archived") or False)

    @property
    def created_at(self) -> str | None:
        return self.metadata.get("created_at")

    @property
    def updated_at(self) -> str | None:
        return self.metadata.get("updated_at")

    def to_dict(self) -> dict[str, Any]:
        """Return the API representation, retaining unknown metadata fields."""

        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title,
            "type": self.type,
            "tags": self.tags,
            "summary": self.summary,
            "author": self.author,
            "archived": self.archived,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": self.metadata,
        }


class ItemStore:
    """Scan immediate child folders of the originals directory."""

    def __init__(self, originals_dir: str | Path):
        self.originals_dir = Path(originals_dir)

    def list_items(self) -> list[Item]:
        if not self.originals_dir.exists():
            return []
        if not self.originals_dir.is_dir():
            raise NotADirectoryError(
                f"Originals path is not a directory: {self.originals_dir}"
            )

        items: list[Item] = []
        for folder in sorted(self.originals_dir.iterdir(), key=lambda path: path.name):
            # Hidden directories (notably a future .git directory) are not items.
            if folder.name.startswith(".") or not folder.is_dir():
                continue
            meta_path = folder / "meta.yml"
            if not meta_path.is_file():
                continue
            items.append(
                Item(
                    id=folder.name,
                    path=folder,
                    metadata=parse_meta_yaml(meta_path),
                )
            )
        return items

    # ``scan`` reads naturally at call sites and keeps the storage API small.
    scan = list_items


def scan_items(originals_dir: str | Path) -> list[Item]:
    """Functional convenience wrapper around :class:`ItemStore`."""

    return ItemStore(originals_dir).list_items()
