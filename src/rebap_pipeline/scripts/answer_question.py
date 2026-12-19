from datetime import date

import click
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from rebap_pipeline.scripts.ingest_docs import MODEL_NAME
from rebap_pipeline.scripts.search_docs import hybrid_search

INSTRUCTIONS = """
Your task is to answer questions about the German imbalance price (reBAP)
based on the provided context.

Use only the context. After each statement, name the source in brackets,
for example: (Festlegung BK6-12-024, S. 19).
If the answer is not found in the context, respond with "Ich weiß es nicht."
Answer in German.
"""

USER_PROMPT_TEMPLATE = """
Question:
{question}

Context:
{context}
"""


def build_context(search_results) -> str:
    """
    Turn the chunks into one text, each with its title and page
    """
    lines = []
    for row in search_results:
        title, page, text = row[1], row[2], row[3]
        lines.append(f"Source: {title}, S. {page}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines).strip()


def build_prompt(question: str, search_results) -> str:
    """
    Put the question and the context into the template
    """
    context = build_context(search_results)
    prompt = USER_PROMPT_TEMPLATE.format(question=question, context=context)
    return prompt.strip()


@click.command()
@click.argument("question")
@click.option("--day", default=str(date.today()), help="Only use documents valid on this day (YYYY-MM-DD)")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
def run(question, day, pg_url):
    """
    Build the prompt for a question
    """
    model = SentenceTransformer(MODEL_NAME)
    with psycopg.connect(pg_url) as conn:
        register_vector(conn)
        search_results = hybrid_search(conn, model, question, day)

    prompt = build_prompt(question, search_results)
    print(INSTRUCTIONS)
    print(prompt)


if __name__ == "__main__":
    run()