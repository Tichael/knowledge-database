# Knowledge Database — Design Decisions

Living document recording what has been settled and what remains open. Updated throughout the design conversation.

**Last updated:** 2026-12-17 — **all seven aspects discussed and settled.** Only implementation-time details remain (see "Remaining implementation-time details" at the bottom). Ready to move to planning/build.

---

## Project vision

- Software to store, manage, and expose knowledge pieces: documents, notes, pictures, videos, etc.
- Goals: **fast**, relatively easy to use, **clean UI**, usable by **humans and AIs**.
- Deployment: Docker container on the user's server (Unraid, SSD pool + HDD pool, both ZFS), behind a reverse proxy. The container must make **no assumptions about the host** — everything arrives via bind mounts and config.
- Users: the project owner is primary; a couple of other users possible later. Not public, low traffic.
- Purpose: build a personal knowledge collection over several years.

---

## Settled decisions

### Aspect #1 — Storage & data model

1. **Files are the source of truth; the database is a rebuildable index.**
   Worst case (DB/SSD lost): wipe it, run `reindex`, everything is reconstructed from the files. Backups only need to cover the originals.

2. **Layout split:**
   - Originals (precious) → HDD pool, bind-mounted into the container.
   - App state (SQLite DB, thumbnails, extracted-text cache) → SSD pool, disposable/rebuildable.
   - **All paths come from config/env vars — nothing hardcoded.** The container receives whatever mounts the host provides (Unraid share, ZFS dataset, test folder — all identical to the app).

3. **Folder per knowledge item.** Each item is a self-contained folder: its Markdown file (if any) plus all its attachments live together. Single-file folders are fine.

   ```
   originals/
   ├── my-first-note/          ← immutable slug = item ID
   │   ├── meta.yml            ← title, tags, type, author, dates, summary…
   │   ├── note.md
   │   ├── diagram.png
   │   └── source-paper.pdf
   ├── server-rack-photo/
   │   ├── meta.yml
   │   └── rack.jpg
   ```

4. **Naming:** folder name is an **immutable slug** (the item's ID; renaming breaks references). The mutable **title lives in `meta.yml`**. Organization beyond that comes from tags, not nesting.

5. **Metadata: uniform `meta.yml` sidecar** for every item type (notes, PDFs, photos, videos). Human-editable YAML, single source of truth, cached in the DB for fast access. (Chosen over Markdown frontmatter: uniform across types, one place.)

6. **Notes are Markdown files on disk**, not DB rows. Browsable, greppable, editable externally (vim/Obsidian). The app edits files through itself; external edits are detected and committed.

7. **Media inside notes** = relative links to attachment files in the same folder. Never base64 blobs.

8. **Versioning via local Git** — one repo over the whole originals tree.
   - No Git LFS for now: git detects binaries, can't diff/merge them, stores each version whole (accepted cost). Revisit LFS only if repos bloat (additive migration later).
   - App auto-commits on every change it makes; detected external edits get committed too.
   - Commit messages can be simple at first (timestamp etc.); commits under a dedicated identity, real author recorded in `meta.yml` / message when known.
   - History UI: list versions of an item, diff text, restore old version.
   - Working tree stays plain browsable files — the "browse directly if something happens" property survives.

9. **Attachment dedup:** SHA-256 of every attachment recorded; on upload, if the hash already exists, **hard-link** to the existing file instead of copying. Real files in folders, zero extra disk, no DB needed for correctness. (Orthogonal to versioning: git handles text history, hashes handle cross-item duplicates.)

10. **Metadata DB: SQLite** (WAL mode) for metadata, full-text index, and cache. Rebuildable at any time. Low traffic / single writer makes this the right choice — no Postgres.

### Aspect #2 — AI surface

1. **Read AND write.**
   - Reading is the priority: agents search quickly, see a **1–2 line summary** of each hit, then decide whether to read the full piece. (Replaces filling memory files / copying info into project repos.)
   - Writing is wanted: agents quickly organize and store information given to them.
   - Agent writes follow the same rules as human writes: folder structure, `meta.yml`, git commit with the agent recorded as author.

2. **Architecture: one backend, two frontends.**
   - **REST/JSON API = the single backend** (also serves the web UI).
   - **Web app** = human frontend, talks to the REST API.
   - **MCP server** = AI frontend, talks to the same backend.
   - Leaning toward one process/container exposing REST + MCP + static web UI (simplest deployment). MCP over Streamable HTTP fits the hosted/reverse-proxy setup; stdio only matters for local dev tools.

3. **Auth:** superseded by aspect #7 — humans get username/password (phase 1), agents get token-based auth. See #7 for details.

4. **Operations** (REST routes; more can be added later):
   - `search` — full-text search with filters (tags, etc.). **Unifies search + list/browse**: browsing = search with no query (sorted by recency/tags).
   - `get_item` — content + metadata + attachments.
   - `create_item` — creates an item folder. Handles both **note-type items** (markdown + attachments) and **direct file items** (a single PDF/picture/video/etc. + `meta.yml`; no markdown required). Single-file folders are fine (see #1 §3).
   - `update_item` — includes adding/replacing attachments (no separate `add_attachment`).
   - `archive_item` — sets an `archived` flag in `meta.yml` (never deletes); excluded from default search/browse, still retrievable explicitly; git-committed like any change. (See #2 §7.)
   - Read version history.

5. **Speed is a hard requirement** for the search path (agents query constantly; summaries must be cheap to fetch).

6. **Summaries:** optional `summary` field in `meta.yml`; fallback to the first lines of content when absent. Agents fill it in when creating items; humans curate later. Search results include the summary so agents can decide whether to read the full piece.

7. **Archive = flag only, never deletion.** An `archived` value in `meta.yml`; archived items are excluded from default search/browse but remain retrievable explicitly. Committed via git like any change.

8. **MCP transport:** same container/process as the REST API (one binary serves REST + MCP + web UI), Streamable HTTP transport. Chosen as default — no strong user preference; acceptance criterion is that it stays **easy to set up for agents** in the end.

### Aspect #3 — Content types & fidelity

**Principle: store faithfully first, understand later.** Originals are never modified; derived artifacts are cached on the SSD pool and rerunnable (via `reindex`). Phased rollout:

1. **Phase 1 (MVP) — store + thumbnails:**
   - Faithful storage of originals (any type); folder / `meta.yml` / git / dedup machinery.
   - **Thumbnails for images and videos** (ffmpeg poster frame for video); regenerate when a file version changes.
   - No text extraction, no OCR, no transcoding yet.
   - Consequence: MVP full-text search covers only markdown note bodies + `meta.yml` fields (title, tags, summary); other file types become searchable once extraction lands.

2. **Phase 2+ — understanding layer:**
   - Text extraction for documents (PDF first; DOCX/ODT maybe if needed) → feeds search index; API exposes text representation via `get_item`.
   - **OCR for scanned documents/images** — user expects scanned docs in the collection. Possibly via local AI rather than Tesseract; decide later.
   - **Local AI enhancement of stored data** (summaries, auto-tagging, semantic/embedding search, image/video captioning) — direction recorded; details TBD, to be discussed with the search/AI-features discussion.
   - Video transcoding only if browser playback gaps actually hurt.

3. **File-type priorities:**
   - Now: Markdown, PDF, images, videos.
   - Possible later: audio (store + browser playback), Word/ODT (user might have a few).
   - Unlikely: EPUB. Not needed: archives / big blobs.

4. **Video playback:** webapp uses the browser's native player; files the browser can't play get a download link. Transcoding is a later option.

5. **Dependencies:** ffmpeg in the Docker image (video thumbnails now; transcoding later). Lightweight library for image thumbnails.

### Aspect #4 — Search

1. **Full-text engine: SQLite FTS5**, inside the existing DB. No sidecar search engine (Meilisearch/Typesense) for now; revisit only if it actually hurts.

2. **MVP index scope:** markdown note bodies + `meta.yml` fields (title, tags, summary). Other file types become indexed when extraction lands (phase 2).

3. **Query language:**
   - Free text; quoted strings for exact phrases → FTS5 match.
   - Field filters: `tag:…`, `type:…`, `author:…`.
   - Status/date filters: archived included or not (default: excluded); date ranges.
   - Sort: relevance (default), newest, oldest.
   - Browsing = query-less search with sort/filter.

4. **Semantic search & AI features: deferred (phase 2+).**
   - Local AI runs in the **processing phase**: it scans stored data and writes more precise **summaries, tags**, etc. (a metadata-enrichment pipeline).
   - AI-written summaries/tags land in `meta.yml` (files-as-truth), git-committed like any change. Open phase-2 detail: mark provenance (AI vs human) so curated fields stay distinguishable.
   - Embedding/semantic search ("find things related to X") also phase 2+, powering both the UI and agents' `search`.
   - Local AI will likely run as a separate local service (Ollama-like) called over HTTP — keeps the main app language-agnostic. (Noted for later; not a phase-1 concern.)

### Aspect #5 — Tech stack

1. **Backend: Python (FastAPI).** Chosen over Go for the phase-2 ecosystem (PDF extraction, OCR, possible in-process embeddings later). Official MCP Python SDK. Single backend serves REST + MCP + web UI; embedded SQLite (FTS5); git + ffmpeg as system tools in the image.

2. **Frontend: Option A — server-rendered (Jinja2 templates + HTMX + minimal JS islands). SETTLED.**
   - FastAPI renders HTML; HTMX provides search-as-you-type, infinite scroll, inline actions, partial updates — without a full SPA.
   - Single language (Python), no Node toolchain, no build step; templates + static CSS ship in the same container. Consistent with the project's minimal-moving-parts philosophy.
   - Rich interactive components (WYSIWYG editor, diff viewer) are mounted as self-contained JS "islands" on server-rendered pages.
   - The REST API remains the single backend/contract; the frontend is swappable later without touching the core.
   - **Styling: Tailwind CSS** (confirmed).
   - **Theming: light + dark mode from the start** (not deferred). Rationale: with Tailwind's `dark:` variants and CSS variables, doing both up front is less error-prone than retrofitting later, and the complexity delta is minimal. User's reasoning: "less risk of forgetting something."
   - **Design language:** "clean UI" in the sense of Material Design's aesthetic (organized hierarchy, whitespace, subtle depth/polish) — but **Material Design is NOT a hard requirement** (it was an example, not a spec). No full Material component library needed; achieve the look with Tailwind. (Note: official `@material/web` is in maintenance mode anyway, so it wasn't a viable dependency regardless.)

3. **Firm UI requirement: rich WYSIWYG Markdown editor for notes.**
   - Client-side JS component; compatible with Option A (mounted as an island). Does NOT force a SPA.
   - Candidates to evaluate at implementation time: Vditor, Toast UI Editor (Markdown-native, better round-trip fidelity), TipTap (block-editor polish, doc-model based).
   - Key caveat: Markdown round-trip fidelity — files are source of truth, so the editor must not mangle untouched Markdown on save. Test round-trips on real notes; prefer a Markdown-native editor if fidelity matters more than block-editor polish.

---

## Remaining implementation-time details

*(These are build-time choices, not design decisions — all seven design aspects are settled.)*
- **WYSIWYG editor pick:** no user preference; choose at implementation from the candidates in #5 §3, deciding on Markdown round-trip fidelity.
- **Summary fallback exact behavior** (first-lines truncation rules) — define when building search.
- **Phase-2 details** (extraction pipeline, OCR tooling, local-AI service, embeddings, AI provenance marking in `meta.yml`) — discuss when phase 2 begins.
- **Token management UX** (admin page vs config-file editing for agent tokens) — decide at implementation; likely a small admin page.

---

## Settled decisions (continued)

### Aspect #7 — Auth & deployment

1. **TLS:** handled by reverse proxy; app speaks plain HTTP internally. No TLS config in the app or image.

2. **Authentication: pluggable, starting simple.**
   - **Phase 1 (MVP):** username & password stored in a YAML config file (passwords hashed, e.g., bcrypt/argon2). Enough for the primary user + a couple of others.
   - **Design for pluggability:** auth method abstracted so additional methods can be added later without rewriting.
   - **Future methods (not MVP):** Authelia / LLDAP integration (user is deploying these for their services). The app should be able to validate identities from these.
   - **Supersedes** the earlier "bearer tokens for everyone" decision (aspect #2 §3): humans now get username/password initially; agents get tokens.

3. **Agent/LLM access: simple bearer tokens (not full OAuth 2.0).**
   - **Decided: Option 2** — agents present an API token in the `Authorization: Bearer` header; the app validates it against tokens it manages (config/DB).
   - Not a full OAuth 2.0 authorization server. The user's "OAuth token support" request is satisfied by bearer-token auth for now.
   - Tokens stored hashed; manageable via an admin page or config (UX decided at implementation).
   - Future: if Authelia integration arrives, the pluggable auth layer (#7 §2) is where externally-issued token validation would slot in.

4. **Config format: YAML.**
   - Application config (paths, auth users, settings) in a YAML file.
   - Paths still configurable via env vars (container-idiomatic override), but YAML is the primary config surface.

5. **Packaging:**
   - `Dockerfile` for the app container.
   - Bind-mount originals + app-state directories via env vars / config.
   - **No reverse-proxy config included** in the image or repo — user manages their own proxy.
   - No `docker-compose.yml` required (user runs it on Unraid with their own orchestration).

6. **CI/CD: GitHub Actions → GHCR.**
   - Push the `main` image to GHCR; on PRs, run checks (lint, tests) and publish a PR-specific image for testing.
   - Includes auto semver + PR title check.
   - User implements, adapting their existing setup from another project (may land in M0 or M1).
