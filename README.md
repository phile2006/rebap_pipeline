# rebap_pipeline

A data engineering project built on the German reBAP: the quarter hourly balancing energy price (regelzonenübergreifender einheitlicher Bilanzausgleichsenergiepreis). Balancing groups are settled with it. The data is public and published by the four German TSOs on [netztransparenz.de](https://www.netztransparenz.de).

The project starts small (one month of prices in a local DuckDB file) and grows one layer at a time. The commit history shows that growth.


## Questions about the reBAP rules (RAG)

The rules behind the reBAP are spread over many PDFs and changed several times. This part answers questions about them and shows the document and page behind each answer. It uses 17 public documents: model descriptions from the TSOs, rulings from the Bundesnetzagentur and one ACER annex.

```
PDFs -> text -> chunks -> embeddings -> Postgres + pgvector
question + day -> hybrid search -> 5 passages -> local LLM -> answer with sources
```

- **Loading:** each PDF is stored with a hash, so a second run skips unchanged files. A changed file is replaced in one transaction.
- **Search:** vector search finds similar meaning and keyword search finds the same words. Reciprocal rank fusion merges both lists.
- **Date filter:** only documents valid on the chosen day are searched, because old and new rules would mix otherwise.
- **Answer:** a local model (`gemma3:4b` in Ollama) gets only the question and the 5 passages. If the answer is not in them, it is told to say so.

### Results

I wrote 40 questions by hand and labelled the pages that contain the answer. "Found" means that a correct page is in the top 5 (hit rate@5). MRR also rewards a higher position.

| Search | Found, no date filter | Found, with date filter | MRR, with date filter |
|---|---|---|---|
| Keyword | 40.0% | 50.0% | 0.31 |
| Vector | 50.0% | 57.5% | 0.45 |
| Hybrid | 52.5% | **65.0%** | **0.51** |

### Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/download).

```bash
docker volume create rebap_postgres_data
docker compose up -d
docker compose exec -T postgres psql -U root -d rebap < src/rebap_pipeline/sql/docs_schema.sql
uv run python src/rebap_pipeline/scripts/ingest_docs.py
ollama pull gemma3:4b
```

Ask a question, optionally for a day in the past:

```bash
uv run python src/rebap_pipeline/scripts/answer_question.py "Was ist Countertrading?"
uv run python src/rebap_pipeline/scripts/answer_question.py "Wie wird der reBAP berechnet?" --day 2018-07-01
```

Measure the search:

```bash
uv run python src/rebap_pipeline/scripts/evaluate_search.py --method hybrid
```


### Limits

- With 40 questions, one question changes the result by 2.5 points. I also used the same questions to choose the search method.
- The day has to be entered by hand. The program does not read it from the question.
- For 35% of the questions, no correct page is in the top 5.
- The small local model can get details wrong even when the source is right, so the passages are always listed. The score above measures the search, not the answers.
- Formulas are often damaged when text is extracted from the PDFs.


The approach follows the [LLM Zoomcamp](https://github.com/DataTalksClub/llm-zoomcamp) by DataTalks.Club. The loading, the date filter and the labelled questions are my additions.