# Demo questions with verified answers

Answers were computed deterministically from `retail_sales.csv` with DuckDB
(not by an LLM), so they are ground truth for checking the system's output.
Dataset: 12 orders. Dollar figures in USD.

## Structured (SQL / statistics) — on `retail_sales.csv`

| # | Question | Capability | Verified answer |
|---|---|---|---|
| 1 | What are total sales by region? | data_query | North 5230.75, West 2201.50, South 2160.39, East 1055.50 |
| 2 | What is total revenue overall? | data_query | 10648.14 |
| 3 | How many orders are there? | data_query | 12 |
| 4 | How many total units were sold? | data_query | 37 |
| 5 | Which region has the highest total sales? | data_query | North (5230.75) |
| 6 | What is the average sale by category? | statistics | Furniture 1167.69, Electronics 1074.15, Office 202.22 |
| 7 | How many orders per category? | data_query | Electronics 5, Furniture 4, Office 3 |

## Document (RAG) — on `business_policies.md`

| # | Question | Verified answer (from the policy doc) |
|---|---|---|
| 8 | What is the refund window? | 30 days |
| 9 | How long does standard shipping take? | 5 business days |
| 10 | How long is the electronics warranty? | 12 months |

## Predictive (ML) — on `retail_sales.csv`

| # | Question | Capability | Expectation |
|---|---|---|---|
| 11 | Segment the orders into clusters. | prediction | KMeans clustering with a reported silhouette score |
| 12 | Are there anomalies in sales/units? | prediction | Isolation Forest anomaly count + percentage |

> The dataset is tiny, so ML results are illustrative. Each ML answer reports a
> naive baseline and frames predictions as uncertain, never guaranteed.
