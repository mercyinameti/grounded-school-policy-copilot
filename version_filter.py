import json
from datetime import date
from pathlib import Path

CHUNKS_FILE = Path("chunks.json")


def load_chunks(path=CHUNKS_FILE):
    return json.loads(path.read_text(encoding="utf-8"))


def eligible_chunks(chunks, on_date):
    current_date = on_date.isoformat()
    newest_effective = {}

    for chunk in chunks:
        if chunk["effective_date"] > current_date:
            continue
        title = chunk["document"]
        best = newest_effective.get(title)
        if best is None or chunk["effective_date"] > best:
            newest_effective[title] = chunk["effective_date"]

    return [
        chunk
        for chunk in chunks
        if chunk["effective_date"] == newest_effective.get(chunk["document"])
    ]


if __name__ == "__main__":
    chunks = load_chunks()
    for test_date in [date(2026, 11, 29), date(2026, 12, 15), date(2027, 2, 10)]:
        active = eligible_chunks(chunks, test_date)
        late_fee = [chunk["chunk_id"] for chunk in active if chunk["document"] == "Late Fee Policy"]
        print(test_date, late_fee)