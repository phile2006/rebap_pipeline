# rebap_pipeline

A data engineering project built on the German reBAP: the quarter hourly balancing energy price (regelzonenübergreifender einheitlicher Bilanzausgleichsenergiepreis). Balancing groups are settled with it. The data is public and published by the four German TSOs on [netztransparenz.de](https://www.netztransparenz.de).

The project starts small (one month of prices in a local DuckDB file) and grows one layer at a time. The commit history shows that growth.