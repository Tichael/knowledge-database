# Knowledge Database — Build Plan

Companion to `DECISIONS.md`. This document sequences the work into milestones: an MVP, fast-follows, and subsequent phases. All design decisions referenced here are settled in `DECISIONS.md`.

**Last updated:** 2026-12-17 — initial draft; reordered so the human UI (M2) precedes the MCP surface (M3) per user preference; Git auto-commit confirmed for day 1.

---

## How to read this

- **Milestones 0–3 = the MVP.** Each is independently testable and delivers incremental value. The human UI (M2) is deliberately built *before* the MCP surface (M3) so the whole backend can be validated end-to-end through the browser first. The MVP is "complete" after Milestone 3 (store + browse + search notes/files, web UI *and* agent API both working).
- **Milestone 4 = fast-follows** (thumbnails, Git history UI, hardening) — right after the MVP, per the agreed scope.
- **Phase 2+ = the understanding layer** (extraction, OCR, local AI, semantic search) and beyond.
- Each milestone lists **Goal / Scope / Out of scope / Key work / Definition of done / Risks**.

## Guiding principles (from DECISIONS.md)

1. **Files are the source of truth; the database is a rebuildable index.** Never lose or corrupt originals; everything derived can be rebuilt via `reindex`.
2. **Config-driven paths, no host assumptions.** Originals and app-state directories come from config/env; the container just receives bind mounts.
3. **Minimal moving parts.** SQLite over Postgres, FTS5 over a search sidecar, no LFS, server-rendered UI over a SPA.
4. **One backend, three consumers.** REST API is the single contract; web UI, MCP server, and agents all talk to it.
5. **Store faithfully first, understand later.** Originals are never modified; derived artifacts are cached and rerunnable.

---

## Proposed repository layout

```
knowledge-database/
├── app/
│   ├── main.py              # FastAPI app: mounts REST + MCP + web UI
│   ├── config.py            # YAML config + env-var overrides
│   ├── db.py                # SQLite (WAL) schema, connections, migrations
│   ├── storage/
│   │   ├── items.py         # item CRUD: folder model, meta.yml, immutable slug
│   │   ├── files.py         # file ops, SHA-256 dedup + hard-links
│   │   ├── git.py           # repo init, auto-commit, history queries
│   │   └── thumbnails.py    # image/video thumbnail generation (M4)
│   ├── search/
│   │   ├── index.py         # FTS5 indexing + reindex
│   │   └── query.py         # query-language parser (free text, filters, sort)
│   ├── api/
│   │   ├── routes.py        # REST endpoints
│   │   └── schemas.py       # request/response models
│   ├── mcp/
│   │   └── server.py        # MCP server (tools mirror the API)
│   ├── auth/
│   │   ├── core.py          # pluggable auth abstraction, bearer tokens
│   │   └── users.py         # username/password from config (hashed)
│   ├── web/
│   │   ├── routes.py        # server-rendered pages (Jinja2 + HTMX)
│   │   └── templates/       # Jinja2 templates
│   └── static/              # Tailwind CSS, JS islands (editor, diff viewer)
├── tests/
├── config.example.yaml
├── Dockerfile
├── pyproject.toml
├── DECISIONS.md
└── PLAN.md
```

---

## Milestone 0 — Foundations (walking skeleton)

**Goal:** a running app that proves the architecture end-to-end with minimal features, de-risking the stack early.

**Scope (in):**
- Python project scaffolding (`pyproject.toml`, package structure, dev tooling).
- Config loading: YAML file + env-var overrides; resolves `originals_dir` and `app_state_dir`.
- SQLite (WAL) schema skeleton + connection management.
- Storage skeleton: scan `originals_dir`, recognize folder-per-item, parse `meta.yml`, assign immutable slug as item ID.
- One REST endpoint: `GET /items` (list items from the filesystem, no search yet).
- `Dockerfile` that builds and runs a minimal FastAPI responding to a health check.
- **CI/CD (GitHub Actions → GHCR):** build the Docker image; on PRs run checks (lint, tests) and publish a PR-specific image for testing; push the `main` image to GHCR. Includes auto semver + PR title check. *(User to implement, adapting their existing setup from another project; may land in M0 or M1.)*

**Out of scope:** search, writes, auth, UI, MCP, Git.

**Key work:**
- Set up FastAPI + config + DB modules.
- Implement `meta.yml` parsing (read-only for now) and slug derivation.
- Wire a `/healthz` and `/items` endpoint.
- Get the Docker image building and running locally against a test folder.

**Definition of done:**
- App boots in a container, reads config, lists items found on disk.
- `meta.yml` of a sample item is correctly parsed.
- A test folder of sample items can be pointed at via config.
- CI workflow builds and pushes the image to GHCR; PRs get checks + a published PR image.

**Risks:** low. This is deliberately thin; its purpose is to validate the skeleton.

---

## Milestone 1 — Core backend: storage, versioning, search, API

**Goal:** the "files as truth" layer is solid and the REST API is fully functional (testable via curl / agents, before any UI).

**Scope (in):**
- **Item CRUD:** `create_item` (note-type: markdown + attachments, OR direct file items: a single PDF/picture/video/etc. + `meta.yml`, no markdown required), `get_item`, `update_item`, `archive_item` (archive = `archived` flag in `meta.yml`, never deletion).
- **meta.yml:** read/write, including `title`, `tags`, `summary`, `author`, `archived`, dates.
- **File operations:** add/replace attachments; SHA-256 dedup + hard-links.
- **Git versioning:** init repo over `originals_dir`; **auto-commit on every change** (app edits and detected external edits); dedicated commit identity; real author recorded when known. *(See risk note on Git timing.)*
- **Search:** FTS5 index over note bodies + `meta.yml` fields (title, tags, summary); query-language parser (free text, quoted phrases, `tag:`/`type:`/`author:` filters, archived toggle, date ranges, relevance/newest/oldest sort); `search` endpoint that also serves browsing (query-less = recency/tag sort).
- **Reindex:** full rebuild of the DB index from files.
- **REST API:** all operations above, with request/response schemas.
- **Auth:** pluggable abstraction; username/password from config (hashed, bcrypt/argon2) for humans; bearer tokens (stored hashed) for agents.

**Out of scope:** web UI, MCP, thumbnails, Git history *browsing* UI, extraction/OCR.

**Key work:**
- Storage layer (items, files, git modules) with tests.
- FTS5 schema + indexer + query parser.
- REST routes + auth middleware.
- Dedup + hard-link logic.
- Git auto-commit hooks into every write path.

**Definition of done:**
- Can create/read/update/archive items via REST; files and `meta.yml` are correct on disk.
- Each change produces a git commit; external file edits are detected and committed.
- Search returns relevant, filtered, sorted results; archived items excluded by default.
- Reindex reconstructs the DB from a wiped state.
- Auth: unauthenticated requests rejected; valid human login and agent bearer token accepted.
- Unit tests for storage, dedup, search, and auth.

**Risks:**
- **Git timing (decided):** Git *auto-commit* is in the MVP — history recording from day one (foundational, cheap, protects data). The Git *history browsing/diff/restore UI* is a fast-follow (M4). Confirmed by the user.
- **FTS5 query-language edge cases** (filter parsing, phrase handling) — cover with tests.
- **Dedup + git interaction:** hard-linked files and git each need care; test that both behave correctly together.

---

## Milestone 2 — Human UI (web app + editor)

**Goal:** humans can browse, search, view, and edit the knowledge base in a browser. Built *before* the MCP surface on purpose, so the whole backend (storage, search, API, auth) can be validated end-to-end through the browser first.

**Scope (in):**
- Server-rendered pages (Jinja2 + HTMX): browse (query-less search), search with the query language, item view, item edit.
- **WYSIWYG Markdown editor** as a JS island (pick at implementation from Vditor / Toast UI / TipTap; decide on Markdown round-trip fidelity).
- Clean, Material-inspired aesthetic via Tailwind; **light + dark mode from the start** (CSS variables + `dark:` variants, theme toggle).
- Note rendering (Markdown → HTML) for viewing.
- Basic item management in the UI (create, edit, archive).
- Minimal token/user admin (create/revoke agent tokens; the auth from M1 needs a surface).

**Out of scope:** MCP/agent surface (M3), thumbnails (M4), Git history UI (M4), extraction.

**Key work:**
- Template + HTMX interaction patterns (search-as-you-type, pagination/infinite scroll).
- Evaluate and integrate the WYSIWYG editor; **test round-trip fidelity on real notes**.
- Tailwind setup + light/dark theming.
- Auth pages (login) + token admin.

**Definition of done:**
- Can log in, browse, search (with filters/sort), open an item, and edit a note in the WYSIWYG editor.
- Saving an edited note writes correct Markdown to disk and commits to git.
- Light and dark mode both work; UI is clean and responsive.
- **Validation checkpoint:** a real note + attachments can be created, found via search, read, and edited in the browser — confirming the backend works before the MCP surface is added.

**Risks:**
- **WYSIWYG round-trip fidelity** is the biggest UI risk (files are source of truth; the editor must not mangle untouched Markdown). Mitigate by testing early on real notes and preferring a Markdown-native editor if fidelity matters more than block-editor polish.
- HTMX + JS-island integration points (editor mount, diff viewer later) need care.

---

## Milestone 3 — Agent surface (MCP) → MVP COMPLETE

**Goal:** agents can read, search, and write the knowledge base — the "usable by AIs" half. After this milestone the MVP is complete: store + browse + search notes/files, with web UI *and* agent API both working.

**Scope (in):**
- MCP server using the official Python SDK, **Streamable HTTP transport**, served from the same app/process as the REST API.
- Tools mirroring the API: `search`, `get_item`, `create_item`, `update_item`, `archive_item`, read version history.
- Search results include the **summary** (from `meta.yml`, falling back to first lines of content) so agents can decide whether to read the full piece.
- Agent writes follow the same rules as human writes (folder structure, `meta.yml`, git commit with the agent recorded as author).
- Bearer-token auth for agent connections.

**Out of scope:** thumbnails, extraction.

**Key work:**
- Stand up the MCP server alongside FastAPI.
- Implement tools as thin wrappers over the same storage/search services the REST API and web UI use (no duplicated logic).
- Wire auth.
- Document how to connect an agent (config snippet).

**Definition of done:**
- An MCP client can connect over Streamable HTTP, authenticate, and call each tool.
- `search` returns summaries; `get_item` returns full content + metadata.
- `create_item` / `update_item` by an agent produce correct files + git commits attributed to the agent.
- A short "connect your agent" doc exists.
- **MVP acceptance:** a real note + attachments can be created, found via search, read, and edited — by both a human (browser, M2) and an agent (MCP).

**Risks:**
- **MCP transport specifics** (Streamable HTTP session handling) — validate against a real client early.
- Keeping MCP tools and REST routes in sync — mitigate by sharing the same service layer.

---

## Milestone 4 — Fast-follows & hardening

**Goal:** the enhancements that were deferred from the MVP, plus deployment polish.

**Scope (in):**
- **Thumbnails:** images (lightweight library) and videos (ffmpeg poster frame); regenerate when a file version changes; shown in browse/item views.
- **Git history UI:** list versions of an item, diff text, restore an old version.
- **Video playback:** browser-native `<video>` player; download link fallback for unplayable formats.
- **Docker hardening:** multi-stage build if useful, non-root user, health checks, volume documentation.
- **Documentation:** README (setup, config reference, agent connection), deployment notes for Unraid (bind mounts, no reverse-proxy config included per decisions).
- **Config finalization:** `config.example.yaml` with all settings documented.

**Out of scope:** extraction/OCR/local AI (Phase 2), transcoding, Authelia/LLDAP.

**Definition of done:**
- Thumbnails appear for images and videos in the UI.
- Item history is browsable with diffs and restore.
- The Docker image is production-ready and documented; deployment to the Unraid server works behind the existing reverse proxy.

**Risks:**
- ffmpeg in the image increases size (accepted; needed for video thumbnails).
- Large binaries in git may bloat the repo over time — monitor; LFS migration is an additive escape hatch (per DECISIONS.md #1 §8).

---

## Phase 2 — Understanding layer

**Goal:** the app *understands* stored content, not just stores it. Discuss details when this phase begins.

**Scope (indicative):**
- **Text extraction:** PDF first (DOCX/ODT maybe if needed) → feeds the search index; API exposes text representation via `get_item`.
- **OCR** for scanned documents/images (likely via local AI rather than Tesseract; decide later).
- **Local AI enrichment pipeline:** scans stored data and writes precise **summaries, tags**, etc. into `meta.yml` (files-as-truth, git-committed), with **provenance marking** (AI vs human) so curated fields stay distinguishable. Likely a separate local service (Ollama-like) over HTTP.
- **Embeddings / semantic search:** "find things related to X," powering both the UI and agents' `search`.
- **Extended search index:** extracted text becomes searchable.

**Definition of done:** TBD at phase start (depends on local-AI service choice and scope).

---

## Phase 3+ — Future enhancements (backlog)

- Video transcoding (only if browser playback gaps actually hurt).
- More file types: audio (store + browser playback), Word/ODT.
- Authelia / LLDAP integration via the pluggable auth layer.
- Multi-user improvements (beyond "a couple of users").
- Performance optimization as the collection grows.
- Any phase-2 features that prove valuable (e.g., auto-tagging on ingest).

---

## Cross-cutting concerns (apply to all milestones)

- **Testing:** unit tests for storage, dedup, search, auth, and git integration from Milestone 1 onward. Keep a sample "test knowledge base" folder for integration tests.
- **Config:** every path/setting documented in `config.example.yaml`; env vars override YAML.
- **Idempotency / rebuildability:** `reindex` must always reconstruct the DB from files; never make the DB a hard dependency for originals.
- **No host assumptions:** everything arrives via bind mounts + config; test against a plain folder before the Unraid server.
- **Security:** passwords and tokens stored hashed; app speaks plain HTTP internally (TLS at the reverse proxy); no secrets in the repo.

---

## Open items carried from DECISIONS.md (build-time, not blockers)

- WYSIWYG editor pick (M2) — decide on round-trip fidelity.
- Summary fallback truncation rules (M1/M2) — define when building search.
- Token management UX (M2) — admin page vs config editing.
- Phase-2 specifics (extraction pipeline, OCR tooling, local-AI service, embeddings, AI provenance) — discuss at phase start.

---

## Suggested next step

Start with **Milestone 0** (walking skeleton) to validate the stack end-to-end, then proceed through Milestones 1–3 to complete the MVP (human UI at M2, agent surface at M3). Each milestone's "Definition of done" is the acceptance bar.