import hashlib
import csv
import unicodedata
import click
import pymupdf
import requests
from sentence_transformers import SentenceTransformer
import psycopg
from pgvector.psycopg import register_vector
from pathlib import Path

MODEL_NAME = "intfloat/multilingual-e5-small"
SCHEMA = Path(__file__).parents[1] / "sql" / "docs_schema.sql"

def clean_text(text: str) -> str:
    """
    Normalize Unicode characters and collapse whitespace
    """
    text = unicodedata.normalize("NFKC", text)
    return " ".join(text.split())


def download(url: str) -> bytes:
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    if not response.content.startswith(b"%PDF"):
        raise ValueError(f"Not a PDF: {url}")
    return response.content


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_pages(data: bytes) -> list[tuple[int, str]]:
    pages = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for i in range(doc.page_count):
            text = str(doc.load_page(i).get_text())
            pages.append((i + 1, clean_text(text)))
    return pages

def split_text(text: str, size: int = 1200, overlap: int = 200) -> list[str]:
    """
    Split text into overlapping chunks, cutting only at spaces
    """
    chunks = []
    start = 0
    while start < len(text):
        end = start + size
        if end >= len(text):
            chunks.append(text[start:])      # the rest of the text, from start on
            break

        cut = text.rfind(" ", start + overlap, end)
        if cut == -1:
            cut = end
        chunks.append(text[start:cut])          # the text from start to cut

        space = text.find(" ", cut - overlap, cut)
        start = space + 1 if space != -1 else cut    # the character after that space
    return chunks


def make_chunks(pages: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """
    Split all pages into chunks: (chunk_idx, page, text)
    """
    chunks = []
    for page, text in pages:
        for piece in split_text(text):
            chunks.append((len(chunks), page, piece))
    return chunks


def embed_passages(model, texts: list[str]):
    """
    Turn chunk texts into vectors
    """
    prefixed = [f"passage: {text}" for text in texts]    # put "passage: " in front of each text
    return model.encode(prefixed, normalize_embeddings=True)


def stored_hash(conn, url: str) -> str | None:
    """
    Return the hash from the last run, or None if the document is new
    """
    row = conn.execute("SELECT sha256 FROM docs.documents WHERE url = %s", (url,)).fetchone()
    return row[0] if row else None


def upsert_document(conn, row: dict, digest: str) -> None:
    """
    Insert the document, or update it if the URL already exists
    """
    conn.execute(
        """
        INSERT INTO docs.documents (url, title, doc_type, valid_from, valid_to, lang, sha256)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (url) DO UPDATE SET
            title = EXCLUDED.title,
            doc_type = EXCLUDED.doc_type,
            valid_from = EXCLUDED.valid_from,
            valid_to = EXCLUDED.valid_to,
            lang = EXCLUDED.lang,
            sha256 = EXCLUDED.sha256,
            fetched_at = now()
        """,
        (row["url"], row["title"], row["doc_type"], row["valid_from"],
         row["valid_to"] or None, row["lang"], digest),
    )


def replace_chunks(conn, url: str, chunks, vectors) -> None:
    """
    Delete the old chunks of a document and insert the new ones
    """
    conn.execute("DELETE FROM docs.chunks WHERE url = %s", (url,))
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO docs.chunks (url, chunk_idx, page, text, embedding) VALUES (%s, %s, %s, %s, %s)",
            [(url, idx, page, text, vector) for (idx, page, text), vector in zip(chunks, vectors)],
        )

@click.command()
@click.option("--sources", default="sources.csv", help="CSV with the source documents")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
def run(sources, pg_url):
    """
    Load new and changed source PDFs into Postgres
    """
    with open(sources, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    model = SentenceTransformer(MODEL_NAME)
    with psycopg.connect(pg_url, autocommit=True) as conn:
        conn.execute(SCHEMA.read_text())
        register_vector(conn)

        for row in rows:
            data = download(row["url"])
            digest = sha256_of(data)
            old = stored_hash(conn, row["url"])

            if old == digest:
                upsert_document(conn, row, digest)   
                print(f"unchanged            {row['title']}")
                continue

            chunks = make_chunks(extract_pages(data))
            vectors = embed_passages(model, [text for _, _, text in chunks])

            with conn.transaction():
                upsert_document(conn, row, digest)
                replace_chunks(conn, row["url"], chunks, vectors)

            status = "new" if old is None else "changed"
            print(f"{status:9} {len(chunks):3} chunks  {row['title']}")  

if __name__ == "__main__":
    run()