# Knowledge Database

A files-first personal knowledge database. This branch contains the **milestone 0
walking skeleton**: configuration, a disposable SQLite database, read-only
filesystem discovery, and a minimal FastAPI service.

## Run locally

Python 3.11 or newer is required.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
cp config.example.yaml config.yaml
uvicorn app.main:app --reload
```

The example configuration points at `examples/originals`, so the sample item is
available immediately. Edit `config.yaml` to point at a real originals folder.
The app-state directory is created automatically and contains only disposable
SQLite state.

Configuration is YAML, selected with `CONFIG_PATH` (or `config.yaml` in the
current directory when present). These environment variables override the YAML
values:

| Variable | Purpose |
| --- | --- |
| `ORIGINALS_DIR` | Folder containing one folder per knowledge item |
| `APP_STATE_DIR` | Disposable SQLite/derived-state directory |

Relative YAML paths are resolved relative to the YAML file. Relative environment
overrides are resolved relative to the current working directory. All paths in
the returned configuration are absolute.

## HTTP smoke test

```sh
curl http://127.0.0.1:8000/healthz
curl http://127.0.0.1:8000/items
```

`GET /items` returns a JSON list. Each entry includes the immutable folder name
as both `id` and `slug`, the parsed `meta.yml` fields, and the complete metadata
mapping. Items are read from disk on every request; no search index is required.
Folders without `meta.yml` and hidden directories are ignored.

## Docker smoke test

```sh
docker build -t knowledge-database:m0 .
docker run --rm -p 8000:8000 \
  -v "$PWD/examples/originals:/data/originals:ro" \
  -v "$PWD/data/app-state:/data/app-state" \
  knowledge-database:m0
```

The image listens on port 8000 and has a `/healthz` health check. Mount originals
read-only and app state on a separate writable volume. Both paths and the config
file can be overridden with environment variables.

## Checks

```sh
ruff check .
pytest
```

Milestone 0 intentionally does **not** include search, writes, authentication,
the human UI, MCP, Git versioning, or CI/CD. The GitHub Actions/GHCR workflow is
being handled separately by the repository owner.
