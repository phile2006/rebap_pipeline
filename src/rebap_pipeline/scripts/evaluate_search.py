import csv

import click
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from rebap_pipeline.scripts.ingest_docs import MODEL_NAME
from rebap_pipeline.scripts.search_docs import hybrid_search, keyword_search, search
from datetime import date


def load_questions(path: str) -> dict:
    """
    Read the CSV: {question: {"type": ..., "day": ..., "pages": [(url, page), ...]}}
    """
    questions = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["question"]
            if question not in questions:
                day = row["day"] or str(date.today())
                questions[question] = {"type": row["type"], "day": day, "pages": []}
            questions[question]["pages"].append((row["url"], int(row["page"])))
    return questions


def rank_of_first_hit(results, pages) -> int | None:
    """
    Return the position (1 = best) of the first correct page, or None
    """
    for rank, row in enumerate(results, start=1):
        url = row[0]
        page = row[2]
        if (url, page) in pages:
            return rank
    return None


def hit_rate(ranks: list) -> float:
    """
    Share of questions with a correct page in the top 5
    """
    found = 0
    for rank in ranks:
        if rank is not None:
            found = found + 1
    return found / len(ranks)


def mrr(ranks: list) -> float:
    """
    Average points: 1st place = 1, 2nd = 1/2, 3rd = 1/3, not found = 0
    """
    points = 0
    for rank in ranks:
        if rank is not None:
            points = points + 1 / rank
    return points / len(ranks)


def print_score(name: str, ranks: list) -> None:
    """
    Print top-5 hit rate and MRR for a list of ranks
    """
    print(f"{name:12} {len(ranks):3} questions  found in top 5: {hit_rate(ranks):.1%}  MRR {mrr(ranks):.2f}")


@click.command()
@click.option("--questions", "path", default="eval/questions.csv", help="CSV with the labelled questions")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
@click.option("--method", type=click.Choice(["vector", "keyword", "hybrid"]), default="vector", help="Search method")
def run(path, pg_url, method):
    """
    Measure how often the search finds the right page
    """
    questions = load_questions(path)
    model = SentenceTransformer(MODEL_NAME)
    all_ranks = []
    ranks_by_type = {"definition": [], "detail": [], "ruling": [], "date": []}

    with psycopg.connect(pg_url) as conn:
        register_vector(conn)
        for question, label in questions.items():
            if method == "keyword":
                results = keyword_search(conn, question, label["day"])
            elif method == "hybrid":
                results = hybrid_search(conn, model, question, label["day"])
            else:
                results = search(conn, model, question, label["day"])

            rank = rank_of_first_hit(results, label["pages"])
            all_ranks.append(rank)
            ranks_by_type[label["type"]].append(rank)
            print(f"{rank or '-'}  {label['type']:10}  {question}")

    print()
    for name, ranks in ranks_by_type.items():
        print_score(name, ranks)
    print_score("all", all_ranks)


if __name__ == "__main__":
    run()