"""API response models for the milestone 0 read surface."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.storage.items import Item


class HealthResponse(BaseModel):
    status: str = "ok"


class ItemResponse(BaseModel):
    id: str
    slug: str
    title: str | None = None
    type: str | None = None
    tags: list[str] = Field(default_factory=list)
    summary: str | None = None
    author: str | None = None
    archived: bool = False
    created_at: str | None = None
    updated_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_item(cls, item: Item) -> ItemResponse:
        return cls(**item.to_dict())
