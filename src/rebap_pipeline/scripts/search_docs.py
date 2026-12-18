import click
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from rebap_pipeline.scripts.ingest_docs import MODEL_NAME


def search(conn, model, question: str, limit: int = 5):
    """
    Return the chunks closest to the question: (url, title, page, text, distance)
    """
        
    vector = model.encode(f"query: {question}", normalize_embeddings=True)
    return conn.execute(
        """
        SELECT d.url, d.title, c.page, c.text, c.embedding <=> %s AS distance
        FROM docs.chunks c
        JOIN docs.documents d ON d.url = c.url
        ORDER BY distance
        LIMIT %s
        """,
        (vector, limit),
    ).fetchall()


@click.command()
@click.argument("question")
@click.option("--limit", default=5, help="Number of chunks to show")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
def run(question, limit, pg_url):
    """
    Search the documents for a question
    """
    model = SentenceTransformer(MODEL_NAME)
    with psycopg.connect(pg_url) as conn:
        register_vector(conn)
        for url, title, page, text, distance in search(conn, model, question, limit):
            print(f"{distance:.3f}  p. {page:3}  {title}")
            print(f"       {text[:150]}")


if __name__ == "__main__":
    run()