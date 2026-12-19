import csv
import click
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from rebap_pipeline.scripts.ingest_docs import MODEL_NAME
from rebap_pipeline.scripts.search_docs import search


def load_questions(path: str) -> dict:
    """
    Group the rows by question: {question: (type, {(url, page), ...})}
    """
    questions = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            _, pages = questions.setdefault(row["question"], (row["type"], set()))
            pages.add((row["url"], int(row["page"])))
    return questions


def rank_of_first_hit(results, pages) -> int | None:
    """
    Print top-5 hit rate and MRR for a list of ranks
    """
    for rank, (url, _, page, _, _) in enumerate(results, start=1):
        if (url, page) in pages:
            return rank
    return None


def print_score(name: str, ranks: list) -> None:
    """
    Print hit rate and MRR for a list of ranks
    """
    hit_rate = sum(rank is not None for rank in ranks) / len(ranks)
    mrr = sum(1 / rank for rank in ranks if rank is not None) / len(ranks)
    print(f"{name:12} {len(ranks):3} questions  hit rate {hit_rate:.2f}  MRR {mrr:.2f}")


@click.command()
@click.option("--questions", "path", default="eval/questions.csv", help="CSV with the labelled questions")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
def run(path, pg_url):
    """
    Measure how often the search finds the right page
    """
    questions = load_questions(path)
    model = SentenceTransformer(MODEL_NAME)
    by_type = {}
    with psycopg.connect(pg_url) as conn:
        register_vector(conn)
        for question, (qtype, pages) in questions.items():
            rank = rank_of_first_hit(search(conn, model, question), pages)
            by_type.setdefault(qtype, []).append(rank)
            print(f"{rank or '-'}  {qtype:10}  {question}")

    print()
    for qtype, ranks in by_type.items():
        print_score(qtype, ranks)
    print_score("all", [rank for ranks in by_type.values() for rank in ranks])


if __name__ == "__main__":
    run()