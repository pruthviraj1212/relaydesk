"""Local BM25 search with explicit abstention on low evidence."""

from collections import Counter
from math import log
import re

STOP = set(
    "the and for how what can you this that with from have my our are about please".split()
)


def terms(text):
    return {
        word
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if len(word) > 2 and word not in STOP
    }


def build_index(articles):
    docs = [
        re.findall(r"[a-z0-9]+", (a["title"] + " " + a["body"]).lower())
        for a in articles
    ]
    mean = sum(map(len, docs)) / max(1, len(docs)) or 1
    freq = Counter(term for doc in docs for term in set(doc))
    return (
        [(article, Counter(doc), len(doc)) for article, doc in zip(articles, docs)],
        mean,
        freq,
    )


def suggest(ticket, articles):
    return search(ticket, build_index(articles))


def search(ticket, index):
    docs, mean, freq = index
    query = terms(ticket["subject"] + " " + ticket["body"])
    ranked = []
    for article, counts, length in docs:
        hits = query.intersection(counts)
        score = sum(
            log(1 + (len(docs) - freq[t] + 0.5) / (freq[t] + 0.5))
            * counts[t]
            * 2.2
            / (counts[t] + 1.2 * (0.25 + 0.75 * length / mean))
            for t in sorted(hits)
        )
        if len(hits) >= 2 and score >= 1:
            ranked.append(dict(article, score=round(score, 2), hits=sorted(hits)))
    ranked.sort(key=lambda item: -item["score"])
    if not ranked or (
        len(ranked) > 1 and ranked[1]["score"] >= 0.85 * ranked[0]["score"]
    ):
        return dict(sources=ranked[:3], draft="")
    first = ticket["name"].split()[0]
    return dict(
        sources=ranked[:3],
        draft=f"Hi {first},\n\n{ranked[0]['body']}\n\nIf you still need help, reply here and I’ll follow up.",
    )
