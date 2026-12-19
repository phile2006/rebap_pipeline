import click
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from rebap_pipeline.scripts.ingest_docs import MODEL_NAME
from datetime import date


def search(conn, model, question: str, day: str, limit: int = 5):
    """
    Return the chunks closest to the question: (url, title, page, text, distance)
    """
        
    vector = model.encode(f"query: {question}", normalize_embeddings=True)
    return conn.execute(
        """
        SELECT d.url, d.title, c.page, c.text, c.embedding <=> %s AS distance
        FROM docs.chunks c
        JOIN docs.documents d ON d.url = c.url
        WHERE %s::date BETWEEN d.valid_from AND coalesce(d.valid_to, 'infinity')
        ORDER BY distance
        LIMIT %s
        """,
        (vector, day, limit),
    ).fetchall()

def keyword_search(conn, question: str, day: str, limit: int = 5):
    """
    Return the chunks that share the most words with the question
    """
    # Step 1: turn the question into word stems joined with | (OR)
    words = conn.execute(
        "SELECT replace(plainto_tsquery('german', %s)::text, '&', '|')",
        (question,),
    ).fetchone()[0]

    # Step 2: find chunks with at least one of these words, best match first
    return conn.execute(
        """
        SELECT d.url, d.title, c.page, c.text, ts_rank_cd(to_tsvector('german', c.text), %s::tsquery, 1) AS score
        FROM docs.chunks c
        JOIN docs.documents d ON d.url = c.url
        WHERE to_tsvector('german', c.text) @@ %s::tsquery
        AND %s::date BETWEEN d.valid_from AND coalesce(d.valid_to, 'infinity')
        ORDER BY score DESC
        LIMIT %s
        """,
        (words, words, day, limit),
    ).fetchall()


def rrf(result_lists, limit: int = 5, k: int = 60):
    """
    Merge ranked lists: each list gives a chunk 1 / (k + rank) points
    """
    scores = {}
    rows = {}
    for results in result_lists:
        for rank, row in enumerate(results, start=1):
            key = (row[0], row[2], row[3])    # url, page, text
            if key not in scores:
                scores[key] = 0
                rows[key] = row
            scores[key] = scores[key] + 1 / (k + rank)

    best = sorted(scores, key=scores.get, reverse=True)
    return [rows[key] for key in best[:limit]]


def hybrid_search(conn, model, question: str, day: str, limit: int = 5):
    """
    Combine vector and keyword search
    """
    vector_results = search(conn, model, question, day, 20)
    keyword_results = keyword_search(conn, question, day, 20)
    return rrf([vector_results, keyword_results], limit)


@click.command()
@click.argument("question")
@click.option("--day", default=str(date.today()), help="Only use documents valid on this day (YYYY-MM-DD)")
@click.option("--limit", default=5, help="Number of chunks to show")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
def run(question, day, limit, pg_url):
    """
    Search the documents for a question
    """
    model = SentenceTransformer(MODEL_NAME)
    with psycopg.connect(pg_url) as conn:
        register_vector(conn)
        results = hybrid_search(conn, model, question, day, limit)
        for rank, row in enumerate(results, start=1):
            title, page, text = row[1], row[2], row[3]
            print(f"{rank}  p. {page:3}  {title}")
            print(f"   {text[:150]}")


if __name__ == "__main__":
    run()