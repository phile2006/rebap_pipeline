import duckdb

con = duckdb.connect("rebap.duckdb")

con.execute("""
    CREATE OR REPLACE TABLE rebap_raw AS
    SELECT *
    FROM read_csv(
        'csv/rebap_utc.csv',
        delim = ';',
        decimal_separator = ',',
        header = true
    )
""")

print(con.execute("Describe rebap_raw").fetchall())
print(con.execute("SELECT COUNT(*) FROM rebap_raw").fetchone())