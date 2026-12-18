import hashlib
import csv
import unicodedata
import click
import pymupdf
import requests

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

@click.command()
@click.option("--sources", default="sources.csv", help="CSV with the source documents")
@click.option("--show", type=int, help="Print the first page of row N")
def run(sources, show):
    """
    Download the source PDFs and extract their text
    """
    with open(sources, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total = 0
    for i, row in enumerate(rows, start=1):
        data = download(row["url"])
        digest = sha256_of(data)
        pages = extract_pages(data)
        chars = sum(len(page[1]) for page in pages)
        chunks = make_chunks(pages)
        total += len(chunks)
        print(f"{i:2} {digest[:8]} {len(pages):3} pages {chars:6} chars {len(chunks):3} chunks  {row['title']}")
        if show == i:
            print(pages[0][1])
    print(f"total: {total} chunks")   
    
if __name__ == "__main__":
    run()