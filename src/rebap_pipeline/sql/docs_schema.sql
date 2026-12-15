CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS docs;

Create TABLE IF NOT EXISTS docs.documents(
    url text PRIMARY KEY,
    title text not null,
    doc_type text not null CHECK (doc_type IN ('modellbeschreibung', 'festlegung', 'eu')),
    valid_from date not null,
    valid_to date CHECK (valid_to >= valid_from),
    lang text not null,
    sha256 text not null,
    fetched_at timestamptz not null default now()
);

CREATE TABLE IF NOT EXISTS docs.chunks(
    url text not null REFERENCES docs.documents (url) ON DELETE CASCADE,
    chunk_idx integer not null,
    page integer not null,
    text text not null,
    embedding vector(384) not null,
    PRIMARY KEY (url, chunk_idx)
);

