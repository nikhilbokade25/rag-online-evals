"""Split the documents into chunks and store them in a local Chroma database."""

import re

import chromadb
from chromadb.config import Settings

from src import config

MAX_CHARS = 1000  # The default embedding model ignores text past ~256 tokens.


def split(markdown: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Split on headings, then on paragraphs. Every chunk starts with its headings."""
    title, sections, heading, lines, in_code = "", [], "", [], False
    for line in markdown.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        match = None if in_code else re.match(r"(#{1,4}) (.+)", line)
        if not match:
            lines.append(line)
            continue
        sections.append((heading, "\n".join(lines)))
        lines = []
        if len(match[1]) == 1:
            title, heading = match[2], match[2]
        else:
            heading = f"{title} > {match[2]}"
    sections.append((heading, "\n".join(lines)))

    chunks = []
    for heading, body in sections:
        current = ""
        for paragraph in re.split(r"\n\s*\n", body):
            while len(paragraph) > max_chars:  # e.g. a long code block
                cut = paragraph.rfind("\n", 1, max_chars)
                cut = cut if cut > 0 else max_chars
                if current.strip():
                    chunks.append(f"{heading}\n\n{current.strip()}")
                    current = ""
                chunks.append(f"{heading}\n\n{paragraph[:cut].strip()}")
                paragraph = paragraph[cut:]
            if current and len(current) + len(paragraph) > max_chars:
                chunks.append(f"{heading}\n\n{current.strip()}")
                current = ""
            current += paragraph + "\n\n"
        if current.strip():
            chunks.append(f"{heading}\n\n{current.strip()}")
    return chunks


def open_db():
    return chromadb.PersistentClient(
        path=str(config.CHROMA_DIR), settings=Settings(anonymized_telemetry=False)
    )


def main():
    files = sorted(config.DOCS_DIR.glob("*.md"))
    if not files:
        raise SystemExit("No documents found. Run: uv run python -m src.fetch_docs")

    db = open_db()
    if config.COLLECTION in [c.name for c in db.list_collections()]:
        db.delete_collection(config.COLLECTION)
    collection = db.create_collection(config.COLLECTION, metadata={"hnsw:space": "cosine"})

    ids, texts, metadatas = [], [], []
    for file in files:
        for number, chunk in enumerate(split(file.read_text(encoding="utf-8"))):
            ids.append(f"{file.stem}-{number}")
            texts.append(chunk)
            metadatas.append({"source": file.stem.replace("__", "/")})

    for i in range(0, len(ids), 100):
        collection.add(ids=ids[i : i + 100], documents=texts[i : i + 100], metadatas=metadatas[i : i + 100])
        print(f"embedded {min(i + 100, len(ids))}/{len(ids)} chunks")
    print("Done.")


if __name__ == "__main__":
    main()
