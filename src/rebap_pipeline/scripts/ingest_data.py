#!/usr/bin/env python
# coding: utf-8

import click
import pandas as pd
from sqlalchemy import create_engine
from tqdm.auto import tqdm

dtype = {
    "Zeitzone": "string",
    "von": "string",
    "bis": "string",
    "Einheit": "string",
    "reBAP unterdeckt": "float64",
    "reBAP ueberdeckt": "float64",
}

parse_dates = ["Datum"]

@click.command()
@click.option('--pg-user', default='root', help='PostgreSQL user')
@click.option('--pg-pass', default='root', help='PostgreSQL password')
@click.option('--pg-host', default='localhost', help='PostgreSQL host')
@click.option('--pg-port', default=5432, type=int, help='PostgreSQL port')
@click.option('--pg-db', default='rebap', help='PostgreSQL database name')
@click.option('--csv-path', default="csv/rebap_utc.csv", help='Path to the CSV file')
@click.option('--target-table', default='rebap_raw', help='Target table name')
@click.option('--chunksize', default=1000, type=int, help='Chunk size for reading CSV')
def run(pg_user, pg_pass, pg_host, pg_port, pg_db, csv_path, target_table, chunksize):
    """Ingest reBAP data into PostgreSQL."""

    engine = create_engine(f"postgresql+psycopg://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{pg_db}")

    df_iter = pd.read_csv(
        csv_path,
        sep=";",
        decimal=",",
        dtype=dtype,
        parse_dates=parse_dates,
        date_format="%d.%m.%Y",
        iterator=True,
        chunksize=chunksize,
    )

    first = True

    for df_chunk in tqdm(df_iter):
        if first:
            df_chunk.head(0).to_sql(
                name=target_table,
                con=engine,
                if_exists="replace"
            )
            first = False

        df_chunk.to_sql(
            name=target_table,
            con=engine,
            if_exists="append"
        )

if __name__ == "__main__":
    run()
