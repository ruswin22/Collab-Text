# Collab Edit — Decentralized Collaborative Text Editor

A **Google Docs-style** collaborative text editor with **no central server**. Each user runs their own local Django instance and connects directly to peers. Concurrent edits are resolved using a **CRDT (Conflict-free Replicated Data Type)** with fractional indexing, ensuring all nodes converge to the same document state — automatically, and without coordination.

---

## Table of Contents

- [Features](#features)
- [Technologies](#technologies)
- [Architecture](#architecture)
- [Data Flow](#data-flow)
- [Project Structure](#project-structure)
- [Getting Started (Local)](#getting-started)
- [Getting Started (Docker)](#getting-started-docker)
- [Testing P2P Sync](#testing-p2p-sync)

---

## Features

- ✅ Real-time collaborative editing via WebSockets
- ✅ Decentralized — no master server required
- ✅ Conflict-free concurrent edits (CRDT fractional indexing)
- ✅ Peer-to-peer operation broadcasting over HTTP
- ✅ Fast text buffer using a **Piece Table** data structure
- ✅ Automatic convergence — all peers always reach the same state

---

## Technologies

| Layer | Technology |
|---|---|
| Backend Framework | [Django 6](https://www.djangoproject.com/) |
| ASGI Server | [Daphne](https://github.com/django/daphne) |
| Real-time WebSockets | [Django Channels 4](https://channels.readthedocs.io/) |
| P2P HTTP broadcast | Python `requests` + `threading` |
| Text Buffer | Custom **Piece Table** (Python) |
| Distributed Consistency | Custom **CRDT** — Fractional Indexing (Logoot-style) |
| Database | SQLite (for peer registry only) |
| Frontend | Vanilla HTML + JavaScript |

---

## Architecture

```
┌───────────────────────────────────────────────────────────┐
│                     USER'S BROWSER                        │
│  ┌─────────────────────────────────────────────────────┐  │
│  │         Vanilla JS Editor (textarea)                │  │
│  │  - Diffs keystrokes → sends insert/delete over WS  │  │
│  │  - Applies remote ops to textarea at correct index │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │ WebSocket /ws/editor/           │
└──────────────────────────┼────────────────────────────────┘
                           │
┌──────────────────────────┼────────────────────────────────┐
│                   DJANGO INSTANCE (local)                  │
│                          │                                 │
│  ┌───────────────────────▼──────────────────────────────┐ │
│  │         EditorConsumer (Django Channels)             │ │
│  │  - Receives local ops from browser                  │ │
│  │  - Calls CRDTDocument.local_insert / local_delete   │ │
│  │  - Broadcasts ops to peer nodes (HTTP POST)         │ │
│  └───────────────────────┬──────────────────────────────┘ │
│                          │                                 │
│  ┌───────────────────────▼──────────────────────────────┐ │
│  │              CRDTDocument (in-memory)                │ │
│  │  - char_ids[]: sorted list of fractional CharIDs    │ │
│  │  - chars[]:    parallel list of characters          │ │
│  │  - bisect insert for O(log n) sorted placement      │ │
│  │  - Convergent across all nodes                      │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │      /network/receive_sync/  (HTTP POST endpoint)   │ │
│  │  - Receives remote ops from peer nodes              │ │
│  │  - Calls CRDTDocument.remote_insert / remote_delete │ │
│  │  - Pushes result to browser via Channels group_send │ │
│  └──────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────┘
           │   HTTP POST /network/receive_sync/
           ▼
┌──────────────────────────────────────────────────────────┐
│                 PEER DJANGO INSTANCE                       │
│              (another local server, different port)        │
└──────────────────────────────────────────────────────────┘
```

---

## Data Flow

### Local Edit (User Typing on Node A)

```
User types keystroke
    → Browser diffs textarea (start/end LCS)
    → Sends {type: "local_insert", char, index} over WebSocket
    → EditorConsumer.receive() on Django
    → CRDTDocument.local_insert(char, index)
        → Finds prev_id and next_id in char_ids[]
        → Generates a new fractional CharID between them
        → Inserts CharID and char into sorted parallel lists
        → Returns op: {type, char, id: [serialized CharID]}
    → Op is broadcast via HTTP POST to all known peers
    → Browser receives nothing (it already made the change visually)
```

### Remote Op Received (Node B receives op from Node A)

```
HTTP POST /network/receive_sync/ on Node B
    → receive_sync() view
    → CRDTDocument.remote_insert(char, serialized_id)
        → Deserializes CharID
        → bisect_left to find sorted insertion index
        → Inserts at that index in char_ids[] and chars[]
        → Returns integer index where char landed
    → applied_op = {type, char, id, index} (adds integer index for UI)
    → channel_layer.group_send("editor_sync", ...) — pushes to browser WS
    → EditorConsumer.sync_message() relays op to browser
    → Browser inserts char at index in its textarea, adjusts cursor
```

### CRDT Convergence

Each character receives a **globally unique, sortable `CharID`** composed of a list of `(digit, site_id)` pairs. When two peers insert at the same visual position concurrently:

- Node A generates `CharID([Identifier(500, "A")])`
- Node B generates `CharID([Identifier(700, "B")])`

When each node receives the other's op, `bisect.bisect_left` places them in the correct sorted order deterministically — on both nodes — resulting in identical final text, regardless of network delivery order.

---

## Project Structure

```
Collab-Text/
├── collab_editor/          # Django project config
│   ├── settings.py         # CHANNEL_LAYERS, ASGI_APPLICATION, INSTALLED_APPS
│   ├── asgi.py             # ASGI app with ProtocolTypeRouter (HTTP + WS)
│   ├── routing.py          # WebSocket URL patterns → EditorConsumer
│   └── urls.py             # Root URL config
│
├── core/                   # Editor app
│   ├── crdt.py             # CRDT: Identifier, CharID, CRDTDocument
│   ├── text_buffer.py      # PieceTable (efficient text buffer structure)
│   ├── document.py         # Singleton CRDTDocument per server instance
│   ├── consumers.py        # EditorConsumer (Django Channels WebSocket)
│   ├── views.py            # Serves index.html
│   ├── urls.py             # HTTP URL (GET /)
│   └── templates/core/
│       └── index.html      # Editor UI (vanilla JS)
│
├── network/                # Peer management app
│   ├── models.py           # Peer (url), NodeConfig (site_id)
│   ├── views.py            # /add_peer/, /receive_sync/, /get_peers/
│   └── urls.py             # Network URL patterns
│
├── manage.py
└── requirements.txt        # (see Getting Started)
```

---

## Getting Started

### 1. Clone & set up virtualenv

```bash
git clone <repo-url>
cd Collab-Text

python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install django channels daphne requests
```

### 3. Run database migrations

The database only stores the peer registry (URLs of connected nodes).

```bash
python manage.py makemigrations
python manage.py migrate
```

### 4. Start the server

```bash
python manage.py runserver 8000
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser.

---

## Testing P2P Sync

To test collaborative editing locally, run **two Django instances** on different ports.

### Terminal 1

```bash
source venv/bin/activate
python manage.py runserver 8000
```

### Terminal 2

```bash
source venv/bin/activate
python manage.py runserver 8001
```

### Connect the peers

1. Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) and [http://127.0.0.1:8001/](http://127.0.0.1:8001/) side by side.
2. In the **8000** browser window, type `http://127.0.0.1:8001` into the "Add Peer" input and click **Add Peer**.
3. Start typing in either window — characters will appear in real-time on both.

> **Note:** Peers are one-directional. If you want bidirectional sync, also add `http://127.0.0.1:8000` as a peer on the **8001** window. In a production setup, this exchange would be automated via a discovery handshake.

---

## How CRDT Convergence Works (Brief)

The CRDT uses **Logoot-style fractional indexing**:

- Every character gets a `CharID`: a list of `(digit, site_id)` pairs.
- `CharID`s are globally **totally ordered**: compare digit by digit, depth-first.
- When inserting between two characters with IDs `p1` and `p2`, a new ID is generated randomly in the gap `(p1.digit, p2.digit)` at some depth. If no gap exists at the current level, the algorithm descends to the next level.
- On remote insert, `bisect.bisect_left(char_ids, new_id)` finds the correct sorted position — deterministically and identically on every node.

This guarantees **strong eventual consistency**: if two nodes receive the same set of operations (in any order), their documents will be identical.

---

## Getting Started (Docker)

Docker is the easiest way to spin up two pre-wired peer nodes without any local Python setup.

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/)
- [Docker Compose](https://docs.docker.com/compose/install/) (included with Docker Desktop)

### 1. Build and start both nodes

```bash
docker compose up --build
```

This builds a single image and starts **two containers**:

| Container | Host Port | URL |
|---|---|---|
| `collab_node_a` | 8000 | http://localhost:8000 |
| `collab_node_b` | 8001 | http://localhost:8001 |

Both containers run `migrate` automatically on startup.

### 2. Open both editors

Open [http://localhost:8000](http://localhost:8000) and [http://localhost:8001](http://localhost:8001) side by side in your browser.

### 3. Connect the peers

- In the **port 8000** browser window, type `http://localhost:8001` into the Add Peer field and click **Add Peer**.
- *(Optional)* For bidirectional sync, also add `http://localhost:8000` from the **port 8001** window.

### 4. Start collaborating!

Type in either editor — keystrokes will sync in real-time via CRDT.

### Stopping

```bash
docker compose down
```

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DJANGO_SECRET_KEY` | insecure dev key | Set a strong key in production |
| `DJANGO_DEBUG` | `True` | Set to `False` in production |
| `DJANGO_ALLOWED_HOSTS` | `*` | Comma-separated list of allowed hosts |

### Example production override

```bash
DJANGO_SECRET_KEY=my-secret DJANGO_DEBUG=False DJANGO_ALLOWED_HOSTS=myhost.com docker compose up
```

