"""Read-only REST routes."""

from fastapi import APIRouter, Request

from app.api.schemas import ItemResponse
from app.storage.items import ItemStore

router = APIRouter()


@router.get("/items", response_model=list[ItemResponse], tags=["items"])
def list_items(request: Request) -> list[ItemResponse]:
    """List items directly from the filesystem, without a search index."""

    store: ItemStore = request.app.state.item_store
    return [ItemResponse.from_item(item) for item in store.list_items()]
