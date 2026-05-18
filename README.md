# Job Market Intel

A data pipeline that ingests job postings from the Adzuna API, loads them into DuckDB, and serves a Streamlit dashboard — orchestrated by Airflow and automated via GitHub Actions.

## Architecture

```
Adzuna API → adzuna_client.py → data/raw/*.json
                                      ↓
                               jobs.py → data/jobs.db
                                              ↓
                                       dashboard/app.py (Streamlit)
```

## Tracked roles

- Data Engineer
- Data Analyst
- Analytics Engineer
- MIS Analyst

All 50 US states.

## Quick start

### 1. Clone and configure

```bash
git clone <repo-url>
cd job-market-intel
cp .env.example .env
# Fill in ADZUNA_APP_ID and ADZUNA_APP_KEY
```

Get free API credentials at <https://developer.adzuna.com/>.

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the pipeline manually

```bash
python src/ingestion/adzuna_client.py   # fetches → data/raw/jobs_<timestamp>.json
python src/transform/jobs.py            # loads   → data/jobs.db
```

### 4. Launch the dashboard

```bash
streamlit run dashboard/app.py
```

Open <http://localhost:8501>.

---

## Docker / Airflow

Start Airflow + Streamlit with Docker Compose:

```bash
docker compose up --build
```

- Airflow UI: <http://localhost:8080> (admin / admin)
- Streamlit:  <http://localhost:8501>

The DAG `job_market_pipeline` runs weekly and chains ingest → transform.

---

## GitHub Actions

The workflow `.github/workflows/pipeline.yml` runs every Monday at 09:00 UTC and on `workflow_dispatch`.

Required secrets (Settings → Secrets → Actions):

| Secret           | Description          |
|------------------|----------------------|
| `ADZUNA_APP_ID`  | Adzuna application ID  |
| `ADZUNA_APP_KEY` | Adzuna application key |

The built `data/jobs.db` is uploaded as a workflow artifact after each run.

---

## Dashboard tabs

| Tab | Content |
|-----|---------|
| **Skills** | Horizontal bar chart — top 15 skills by keyword frequency |
| **Salaries** | Sortable table — median min/max salary per city (10+ postings) |
| **Demand** | Bar chart — posting count by role bucket |
| **Remote** | Donut chart — remote/hybrid vs on-site ratio |

## Project structure

```
job-market-intel/
├── src/
│   ├── ingestion/adzuna_client.py   # API fetch + dedup + raw save
│   ├── transform/jobs.py            # DuckDB load + views
│   └── schema.sql                   # DDL reference
├── dashboard/app.py                 # Streamlit UI
├── dags/job_pipeline.py             # Airflow DAG
├── .github/workflows/pipeline.yml  # GitHub Actions
├── data/                            # gitignored runtime data
├── docker-compose.yml
├── requirements.txt
└── .env.example
```
