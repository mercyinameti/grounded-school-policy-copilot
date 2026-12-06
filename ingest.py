import json
import re
from datetime import datetime
from pathlib import Path

DOCUMENTS_DIR = Path("documents")
OUTPUT_FILE = Path("chunks.json")
CLAUSE_PATTERN = re.compile(r"^(\d+)\.\s+(.*)$")
DATE_FORMAT = "%d %B %Y"


def parse_policy(path):
    raw_lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    lines = [line for line in raw_lines if line]

    title = lines[0]
    metadata = {}
    clauses = []

    for line in lines[1:]:
        clause_match = CLAUSE_PATTERN.match(line)
        if clause_match:
            clauses.append((int(clause_match.group(1)), clause_match.group(2)))
        elif ":" in line:
            key, value = line.split(":", 1)
            metadata[key.strip().lower()] = value.strip()

    if "version" not in metadata or "effective date" not in metadata:
        raise ValueError(f"{path.name} is missing a Version or Effective date line")

    version = int(metadata["version"])
    effective_date = datetime.strptime(metadata["effective date"], DATE_FORMAT).date().isoformat()

    return [
        {
            "chunk_id": f"{path.stem}-clause-{number}",
            "document": title,
            "file": path.name,
            "version": version,
            "effective_date": effective_date,
            "clause": number,
            "text": text,
        }
        for number, text in clauses
    ]


def main():
    chunks = []
    files = sorted(DOCUMENTS_DIR.glob("*.txt"))

    for path in files:
        chunks.extend(parse_policy(path))

    OUTPUT_FILE.write_text(json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(chunks)} chunks from {len(files)} documents to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()