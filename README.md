# Retail Pipeline Healthcheck

Prosty projekt data engineering pokazujący, jak można lokalnie zasymulować pracę przy monitorowaniu i utrzymaniu pipeline'u danych. Projekt pobiera surowe pliki CSV, ładuje je do SQLite, wykonuje walidacje jakości, odkłada błędne rekordy do kwarantanny, buduje tabelę faktów i tworzy mały mart sprzedażowy.

Repozytorium jest przygotowane jako projekt portfolio: nie zawiera danych prywatnych ani poufnych, korzysta wyłącznie z danych syntetycznych i da się uruchomić lokalnie bez płatnych usług cloud.

## Co pokazuje projekt

- Orkiestrację prostego pipeline'u w Pythonie.
- Transformacje SQL z joinami, agregacjami i tabelą wynikową.
- Kontrole jakości danych: duplikaty, brakujące referencje, błędne ilości i niepoprawne statusy.
- Kwarantannę rekordów, których nie powinno się ładować do warstwy raportowej.
- Monitoring przebiegów pipeline'u w tabeli `pipeline_runs`.
- Dokumentację operatorską, testy jednostkowe i przykład CI w GitHub Actions.

## Architektura

![Architektura pipeline'u](docs/visualizations/architektura-pipeline.svg)

```mermaid
flowchart LR
    A["Pliki CSV<br/>data/raw"] --> B["Ingest Python"]
    B --> C["Tabele raw<br/>SQLite"]
    C --> D["Kontrole jakości"]
    D --> E["Kwarantanna<br/>quarantined_orders"]
    C --> F["Transformacje SQL"]
    E --> F
    F --> G["Tabela faktów<br/>fact_orders"]
    G --> H["Mart dzienny<br/>mart_daily_sales"]
    H --> I["Raport Markdown + CSV"]
```

## Wynik przykładowego uruchomienia

![Wyniki kontroli jakości](docs/visualizations/wyniki-jakosci.svg)

Dane wejściowe zawierają celowo kilka problemów, żeby pipeline miał co wykrywać. Poprawne zamówienia trafiają do `fact_orders`, a błędne rekordy do `quarantined_orders` razem z powodem odrzucenia.

## Struktura repozytorium

```text
.
|-- data/raw/                 # syntetyczne pliki źródłowe CSV
|-- docs/runbook.md           # krótka instrukcja operacyjna
|-- docs/visualizations/      # proste wizualizacje do README
|-- sql/                      # schemat, transformacje i zapytania debugujące
|-- src/pipeline/             # kod pipeline'u w Pythonie
|-- tests/                    # testy jednostkowe
`-- .github/workflows/ci.yml  # przykład CI
```

## Szybki start

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .

retail-pipeline run
retail-pipeline report
python -m unittest discover -s tests
```

Bez instalowania paczki:

```bash
PYTHONPATH=src python -m pipeline run
PYTHONPATH=src python -m pipeline report
```

PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m pipeline run
python -m pipeline report
```

## Oczekiwany rezultat

Przykładowy run kończy się statusem `SUCCESS_WITH_WARNINGS`, ponieważ dane wejściowe zawierają błędy jakości:

- 21 wierszy źródłowych zostaje wczytanych do warstwy raw,
- 6 zamówień przechodzi do tabeli faktów,
- 5 rekordów trafia do kwarantanny,
- 3 kontrole jakości kończą się ostrzeżeniem lub błędem.

## Dlaczego to pasuje do stażu Data Engineering

Projekt dotyka typowych zadań juniorskich i supportowych: sprawdzenia poprawności danych, debugowania pipeline'u, pracy z SQL, przygotowania prostych raportów, pisania dokumentacji oraz pilnowania, żeby kod był testowalny i możliwy do uruchomienia w CI.

## Pomysły na rozwój

- Przenieść SQLite do Azure SQL, PostgreSQL albo tabel Delta.
- Uruchamiać pipeline cyklicznie przez Airflow, Azure Data Factory lub GitHub Actions.
- Dodać Great Expectations albo Soda do rozbudowanych testów jakości danych.
- Publikować metryki do Azure Monitor, Datadog lub Prometheus.
- Dodać ładowanie inkrementalne na podstawie czasu modyfikacji plików.
