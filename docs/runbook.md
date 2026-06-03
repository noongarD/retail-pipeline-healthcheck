# Runbook pipeline'u

Ten dokument opisuje, jak uruchamiać i debugować lokalny pipeline retail. W środowisku cloud te same kroki można przenieść na Azure Data Factory, Databricks, Azure SQL, storage obiektowy i Azure Monitor.

## Standardowe uruchomienie

```bash
retail-pipeline run
retail-pipeline report
```

Dla danych przykładowych oczekiwany status to `SUCCESS_WITH_WARNINGS`, ponieważ pliki źródłowe zawierają celowo przygotowane błędy jakości.

## Co sprawdzić jako pierwsze przy problemie

1. Czy wszystkie wymagane pliki istnieją w `data/raw`.
2. Jaki jest najnowszy wpis w tabeli `pipeline_runs`.
3. Które kontrole nie przeszły w tabeli `quality_results`.
4. Jakie rekordy trafiły do `quarantined_orders`.
5. Czy po zmianach nadal przechodzą testy.

## Przydatne zapytania SQL

```sql
SELECT *
FROM pipeline_runs
ORDER BY started_at DESC
LIMIT 5;
```

```sql
SELECT check_name, severity, value, threshold, details
FROM quality_results
WHERE run_id = '<run_id>'
  AND passed = 0
ORDER BY severity, check_name;
```

```sql
SELECT reason, COUNT(*) AS records
FROM quarantined_orders
WHERE run_id = '<run_id>'
GROUP BY reason
ORDER BY records DESC;
```

```sql
SELECT *
FROM mart_daily_sales
WHERE run_id = '<run_id>'
ORDER BY order_date, country, category;
```

## Reguły jakości danych

| Reguła | Po co istnieje |
| --- | --- |
| Źródło zamówień nie jest puste | Chroni przed publikacją pustego martu po problemie z ekstrakcją |
| `order_id` jest unikalne | Zapobiega podwójnemu liczeniu przychodu |
| Pola wymagane są uzupełnione | Chroni przed uszkodzonymi joinami i niepełnymi faktami |
| Klient i produkt istnieją w danych referencyjnych | Pilnuje poprawności relacji między tabelami |
| Ilość jest dodatnia | Zapobiega błędnym wyliczeniom wartości zamówienia |
| Status należy do dozwolonego słownika | Utrzymuje stabilne kategorie raportowe |

## Mapowanie na cloud

| Lokalny element projektu | Odpowiednik cloud |
| --- | --- |
| Pliki CSV w `data/raw` | Azure Blob Storage lub ADLS landing zone |
| Runner Python | Databricks job, Azure Function albo container job |
| SQLite | Azure SQL, Synapse, PostgreSQL albo Delta tables |
| Tabela `quality_results` | Dataset monitoringu jakości danych |
| Tabela `quarantined_orders` | Dead-letter table lub ścieżka kwarantanny |
| GitHub Actions | Walidacja CI/CD przed wdrożeniem |
