# RelayDesk

A local support inbox for teams that need to check a policy before answering a customer. Agents can inspect the exact article behind a proposed response, edit it, assign the case or ask a specialist for help.

![Support ticket with draft and matched knowledge article](preview.png)

## Run locally

Python 3.11+ with SQLite. No API key or package installation required.

```sh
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

| Action | Required fields beyond action |
| --- | --- |
| ticket | name, subject, body |
| article | title, body |
| Assign | id, version, owner |
| Resolve, Note, Escalate | id, version, note |
| Reopen | id, version |

Use the numeric API id, not the display number. The single-process server serializes writes. Each ticket change checks a version and commits the event and state together. Unsaved edits survive ticket switches in the current page only.

## Scope

Independent portfolio demo with synthetic cases. Approvals save replies locally. No outgoing email, authentication or tenant isolation is configured. Keep it on loopback with sample data. For a hosted rollout, add identity, access controls, pagination, backups and a delivery queue with retry protection.
