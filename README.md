# RelayDesk

![Assign a billing ticket, add an internal note and approve a policy-backed reply under concurrent API load](demo.gif)

**30-second walkthrough** · Assign a billing ticket, add an internal note and approve a policy-backed reply. The counter tracks a separate local load driver sending four concurrent GET requests to `/api` every 200 ms. It recorded **600 successful reads and 0 errors** while the browser performed the workflow. This is a demonstration with seeded in-memory data, not a capacity test.

A local support inbox for teams that need to check a policy before answering a customer. Agents can inspect the exact article behind a proposed response, edit it, assign the case or ask a specialist for help.

## Start in one command

From the repository root, use [uv](https://docs.astral.sh/uv/) with the committed [lockfile](uv.lock).

```sh
uv run --frozen python server.py
```

Open [the local workspace](http://127.0.0.1:8101). The demo binds to loopback. For authenticated deployment, see the [Dockerfile](Dockerfile) and [operations guide](OPERATIONS.md).

## Architecture

```mermaid
flowchart LR
    T[Ticket or article] --> A[Flask API on Waitress]
    A --> V[Roles and input checks]
    V --> W[Version and retry checks]
    W --> D[(SQLite WAL)]
    D -->|Articles| I[Shared BM25 index]
    D -->|Tickets| R[Rank evidence]
    I --> R
    R --> Q{Clear match?}
    Q -->|Yes| S[Source-backed draft]
    Q -->|No| M[Manual review]
    S --> U[JSON to agent inbox]
    M --> U
    U -->|Approve or escalate| A
```

## Benchmarks

| Retrieval for seven tickets | Median | p95 | Correct policy decisions |
| --- | ---: | ---: | ---: |
| Rebuild BM25 for each ticket | 0.3028 ms | 0.3220 ms | 7/7 |
| Share one index per refresh | 0.0965 ms | 0.1046 ms | 7/7 |

The shared index cut median retrieval time by **68%**. Both paths include indexing and ranking six articles. The script checks identical responses and compares six policy matches and one abstention with hand-set labels. These seven fictional cases are a regression check, too few to estimate real-world accuracy. Timing excludes SQLite, HTTP and rendering.

Run [benchmark.py](benchmark.py) with `uv run --frozen python benchmark.py`. Measured on CPython 3.13.9.

**Method** · Apple M1, macOS ARM64, CPU only. No GPU or VRAM required. Each path runs 50 warm-ups and 500 timed samples in alternating order. The p95 is the 475th sorted observation. Results vary by host.

## Interface

![Support ticket with draft and matched knowledge article](preview.png)

[Mobile preview](mobile.png)

Use **J** and **K** to move between tickets, **/** to search and **R** to focus the draft. On mobile, tap a conversation to read it, then use Inbox to return to the list.

## Run locally

Python 3.11+ with SQLite, Flask and Waitress. No external AI service required.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest -v
python3 server.py
```

Open [the inbox](http://127.0.0.1:8101). Set `DB=:memory:` for a disposable demo. By default the app creates `relay.db` in the working directory. Set `PORT` to change the listener.

## Walk through a case

1. Open Maya’s duplicate charge ticket. Compare the draft with the billing policy and matched terms on the right.
2. Edit the wording, add an internal note and approve the reply. Filter by Resolved to see the history or reopen the case.
3. Open Noah’s procurement ticket. With no matching policy, the assistant leaves the editor empty. Escalate with a note or add a knowledge article about procurement contracts in Japanese and review the new match.

## How the assistant decides

[retrieval.py](retrieval.py) uses English tokenization and BM25 with k1 = 1.2 and b = 0.75. The query combines subject and message. A candidate needs two matching terms and a score of at least 1. If the runner-up scores at least 85% of the best result, the agent must write the reply manually. Scores are ranking signals, not probabilities. Thresholds are demo choices and need evaluation on domain-specific tickets.

The draft wraps the highest-ranked article in a greeting and closing. Retrieval stays local and uses no generative model. English synonyms and paraphrases may be missed. A human reviews every resolution.

## Interface and storage

[server.py](server.py) serves the responsive client and a JSON interface. GET `/api` returns tickets with ranked sources, drafts, event history and articles. POST `/api` accepts JSON and returns the updated snapshot.

| Action | Fields beyond action and key |
| --- | --- |
| ticket | name, subject, body |
| article | title, body |
| Priority | id, version, priority (High, Normal or Low) |
| Assign | id, version, owner |
| Resolve, Note, Escalate | id, version, note |
| Reopen | id, version |

Use the numeric API id, not the display number. The single-process server serializes writes. Each ticket change checks a version and commits the event and state together. Unsaved edits survive ticket switches in the current page only.

## Queue management

Select a workload counter to filter the queue. High priority excludes resolved cases. Change priority from the ticket header. Priority changes are logged alongside notes and assignments. The inbox retains unsaved edits per ticket until reload. Approvals stay in the workspace and no external emails are sent.

Every POST needs a unique string key (use a UUID). Reuse the same key and payload on a network retry. The API returns the latest snapshot without adding another event. A conflicting key or outdated version returns HTTP 409.

## Deployment

[Operations guide](OPERATIONS.md) · [Container build](Dockerfile) · [Compose service](compose.yaml)

The default local demo runs on loopback without credentials. The container requires an operator password and supports a read-only viewer. Both modes seed fictional data. This project has no hosted service attached.
