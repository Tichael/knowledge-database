# Knowledge Database

A files-first personal knowledge database. Originals remain plain files on disk;
SQLite and other derived state are disposable and rebuildable.

## Configuration

Application configuration is YAML. By default, the app looks for `config.yaml` in
the working directory; set `CONFIG_PATH` to use a different file. These
environment variables can override the configuration:

| Variable | Purpose |
| --- | --- |
| `CONFIG_PATH` | Path to the YAML configuration file |
| `ORIGINALS_DIR` | Folder containing one folder per knowledge item |
| `APP_STATE_DIR` | Disposable SQLite/derived-state directory |

Relative YAML paths are resolved relative to the YAML file. Relative environment
overrides are resolved relative to the working directory. The loaded configuration
contains absolute paths.

## Run locally

Python 3.14 or newer is required. The Docker image uses Python 3.15.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
cp config.example.yaml config.yaml
uvicorn app.main:app --reload
```

The example configuration points at `examples/originals`. Edit `config.yaml` to
point at a real originals folder. The app-state directory is created automatically
and contains only disposable SQLite state.

## HTTP API

```sh
curl http://127.0.0.1:8000/healthz
curl http://127.0.0.1:8000/items
```

`GET /items` returns a JSON list. Each entry includes the immutable folder name
as both `id` and `slug`, the parsed `meta.yml` fields, and the complete metadata
mapping. Items are read from disk on every request. Folders without `meta.yml`
and hidden directories are ignored.

## Docker

```sh
docker build -t knowledge-database .
docker run --rm -p 8000:8000 \
  -v "$PWD/examples/originals:/data/originals:ro" \
  -v "$PWD/data/app-state:/data/app-state" \
  knowledge-database
```

The image listens on port 8000 and has a `/healthz` health check. Mount originals
read-only and app state on a separate writable volume. Both paths and the config
file can be overridden with environment variables.

## Development

```sh
ruff check .
ruff format --check .
pytest
```
