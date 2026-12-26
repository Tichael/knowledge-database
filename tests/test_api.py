from pathlib import Path

from fastapi.testclient import TestClient

from app.config import AppConfig
from app.main import create_app


def make_item(root: Path, slug: str, title: str) -> None:
    folder = root / slug
    folder.mkdir(parents=True)
    (folder / "meta.yml").write_text(
        f"title: {title}\ntype: note\ntags: [test]\narchived: false\n",
        encoding="utf-8",
    )
    (folder / "note.md").write_text(f"# {title}\n", encoding="utf-8")


def test_health_and_items_endpoints(tmp_path: Path):
    originals = tmp_path / "originals"
    originals.mkdir()
    make_item(originals, "first-note", "First note")
    config = AppConfig(
        originals_dir=originals,
        app_state_dir=tmp_path / "state",
    )

    with TestClient(create_app(config)) as client:
        health = client.get("/healthz")
        response = client.get("/items")

        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        assert response.status_code == 200
        payload = response.json()
        assert isinstance(payload, list)
        assert len(payload) == 1
        assert payload[0]["id"] == "first-note"
        assert payload[0]["slug"] == "first-note"
        assert payload[0]["title"] == "First note"
        assert payload[0]["tags"] == ["test"]
        assert payload[0]["metadata"]["type"] == "note"

    assert (tmp_path / "state" / "knowledge.db").is_file()


def test_items_are_read_from_the_filesystem_on_each_request(tmp_path: Path):
    originals = tmp_path / "originals"
    originals.mkdir()
    config = AppConfig(originals, tmp_path / "state")

    with TestClient(create_app(config)) as client:
        assert client.get("/items").json() == []
        make_item(originals, "added-later", "Added later")
        payload = client.get("/items").json()

    assert [item["id"] for item in payload] == ["added-later"]
