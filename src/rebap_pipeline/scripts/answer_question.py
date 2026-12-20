from datetime import date

import click
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from rebap_pipeline.scripts.ingest_docs import MODEL_NAME
from rebap_pipeline.scripts.search_docs import hybrid_search
import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
LLM_MODEL = "gemma3:4b"

INSTRUCTIONS = """
Your task is to answer questions about the German imbalance price (reBAP)
based on the provided context.

Use only the context. The passages are numbered [1] to [5].
Answer in one to three full sentences. At the end of each sentence,
write the number of the passage it comes from in square brackets.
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
    Turn the chunks into one text, each with a number, its title and page
    """
    lines = []
    for number, row in enumerate(search_results, start=1):
        title, page, text = row[1], row[2], row[3]
        lines.append(f"[{number}] {title}, S. {page}")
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

def llm(instructions: str, prompt: str) -> str:
    """
    Send the instructions and the prompt to the local model and return its answer
    """
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": LLM_MODEL,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192},
        },
        timeout=300,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


@click.command()
@click.argument("question")
@click.option("--day", default=str(date.today()), help="Only use documents valid on this day (YYYY-MM-DD)")
@click.option("--pg-url", default="postgresql://root:root@localhost:5432/rebap", help="Postgres connection URL")
def run(question, day, pg_url):
    """
    Answer a question from the documents
    """
    model = SentenceTransformer(MODEL_NAME)
    with psycopg.connect(pg_url) as conn:
        register_vector(conn)
        search_results = hybrid_search(conn, model, question, day)

    prompt = build_prompt(question, search_results)
    print(llm(INSTRUCTIONS, prompt))

    print("\nPassages used:")
    for number, row in enumerate(search_results, start=1):
        print(f"[{number}] {row[1]}, S. {row[2]}")


if __name__ == "__main__":
    run()