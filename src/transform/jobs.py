import json
import logging
from pathlib import Path

import duckdb

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
DB_PATH = Path(__file__).resolve().parents[2] / "data" / "jobs.db"

SKILLS = [
    "python", "sql", "dbt", "airflow", "spark", "kafka", "duckdb",
    "snowflake", "databricks", "tableau", "power bi", "aws", "azure",
    "gcp", "docker", "kubernetes",
]

TITLE_BUCKETS = {
    "data engineer": [
        "data engineer", "data engineering", "etl developer", "etl engineer",
        "data platform engineer", "data infrastructure", "data pipeline",
        "data architect", "data integration",
    ],
    "analytics engineer": [
        "analytics engineer", "analytics engineering",
    ],
    "data analyst": [
        "data analyst", "data analysis", "analytics analyst",
        "bi analyst", "bi developer", "business intelligence analyst",
        "reporting analyst", "insights analyst", "visualization analyst",
    ],
    "data scientist / ml": [
        "data scientist", "machine learning engineer", "ml engineer",
        "ai engineer", "research scientist", "applied scientist",
        "data science", "deep learning",
    ],
    "software engineer (data)": [
        "software engineer", "software developer", "backend engineer",
        "platform engineer", "site reliability", "devops engineer",
        "cloud engineer", "infrastructure engineer",
    ],
    "business analyst": [
        "business analyst", "product analyst", "operations analyst",
        "financial analyst", "marketing analyst", "strategy analyst",
    ],
    "mis / systems analyst": [
        "mis analyst", "management information", "systems analyst",
        "business systems analyst", "it analyst",
    ],
}


def load_raw_files() -> list[dict]:
    all_postings: list[dict] = []
    raw_files = sorted(RAW_DIR.glob("jobs_*.json"))
    if not raw_files:
        logger.warning("No raw JSON files found in %s", RAW_DIR)
        return all_postings
    for path in raw_files:
        logger.info("Loading %s", path)
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        all_postings.extend(data)
    logger.info("Loaded %d total postings from %d file(s)", len(all_postings), len(raw_files))
    return all_postings


def create_jobs_table(con: duckdb.DuckDBPyConnection, postings: list[dict]) -> None:
    logger.info("Creating jobs table with %d rows", len(postings))
    con.execute("""
        CREATE OR REPLACE TABLE jobs (
            id            VARCHAR PRIMARY KEY,
            title         VARCHAR,
            company       VARCHAR,
            location_city VARCHAR,
            location_state VARCHAR,
            salary_min    DOUBLE,
            salary_max    DOUBLE,
            description   VARCHAR,
            created       VARCHAR,
            redirect_url  VARCHAR,
            category      VARCHAR
        )
    """)
    if not postings:
        logger.warning("No postings to insert")
        return
    con.executemany(
        """
        INSERT OR REPLACE INTO jobs
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                p["id"], p["title"], p["company"],
                p["location_city"], p["location_state"],
                p.get("salary_min"), p.get("salary_max"),
                p["description"], p["created"],
                p["redirect_url"], p["category"],
            )
            for p in postings
        ],
    )
    count = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    logger.info("Inserted %d rows into jobs table", count)


def create_views(con: duckdb.DuckDBPyConnection) -> None:
    logger.info("Creating analysis views")

    skill_unions = "\n    UNION ALL\n    ".join(
        f"SELECT '{s}' AS skill, SUM(CASE WHEN lower(description) LIKE '%{s}%' THEN 1 ELSE 0 END) AS frequency FROM jobs"
        for s in SKILLS
    )

    con.execute(f"""
        CREATE OR REPLACE VIEW skills_frequency AS
        {skill_unions}
        ORDER BY frequency DESC
    """)
    logger.info("Created view: skills_frequency")

    con.execute("""
        CREATE OR REPLACE VIEW salary_by_city AS
        SELECT
            location_city,
            COUNT(*)                             AS posting_count,
            MEDIAN(salary_min)                   AS median_salary_min,
            MEDIAN(salary_max)                   AS median_salary_max
        FROM jobs
        WHERE salary_min IS NOT NULL
          AND salary_max IS NOT NULL
          AND location_city != ''
        GROUP BY location_city
        HAVING COUNT(*) >= 10
        ORDER BY median_salary_max DESC
    """)
    logger.info("Created view: salary_by_city")

    bucket_cases = "\n".join(
        f"    WHEN lower(title) LIKE '%{keyword}%' THEN '{bucket}'"
        for bucket, keywords in TITLE_BUCKETS.items()
        for keyword in keywords
    )
    con.execute(f"""
        CREATE OR REPLACE VIEW demand_by_role AS
        SELECT
            CASE
{bucket_cases}
                ELSE 'other'
            END AS role_bucket,
            COUNT(*) AS posting_count
        FROM jobs
        GROUP BY role_bucket
        ORDER BY posting_count DESC
    """)
    logger.info("Created view: demand_by_role")

    con.execute("""
        CREATE OR REPLACE VIEW remote_ratio AS
        SELECT
            CASE
                WHEN lower(description) LIKE '%remote%' OR lower(description) LIKE '%hybrid%'
                THEN 'Remote / Hybrid'
                ELSE 'On-site'
            END AS work_type,
            COUNT(*) AS posting_count
        FROM jobs
        GROUP BY work_type
    """)
    logger.info("Created view: remote_ratio")

    con.execute("""
        CREATE OR REPLACE VIEW top_titles AS
        SELECT title, COUNT(*) AS posting_count
        FROM jobs
        WHERE title IS NOT NULL AND title != ''
        GROUP BY title
        ORDER BY posting_count DESC
        LIMIT 30
    """)
    logger.info("Created view: top_titles")


def run() -> None:
    postings = load_raw_files()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    try:
        create_jobs_table(con, postings)
        create_views(con)
        logger.info("Transform complete. DB saved to %s", DB_PATH)
    finally:
        con.close()


def _load_most_recent_raw() -> list[dict]:
    files = sorted(RAW_DIR.glob("jobs_*.json"))
    if not files:
        raise FileNotFoundError(f"No raw JSON files found in {RAW_DIR}")
    path = files[-1]
    logger.info("Loading most recent raw file: %s", path)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _print_summary(con: duckdb.DuckDBPyConnection) -> None:
    total = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    skills = con.execute(
        "SELECT skill, frequency FROM skills_frequency ORDER BY frequency DESC LIMIT 5"
    ).fetchall()

    cities = con.execute(
        "SELECT location_city, ROUND(median_salary_min, 0) FROM salary_by_city ORDER BY median_salary_min DESC LIMIT 5"
    ).fetchall()
    if not cities:
        # fewer postings than the 10-posting threshold — fall back to raw table
        cities = con.execute("""
            SELECT location_city, ROUND(AVG(salary_min), 0)
            FROM jobs
            WHERE salary_min IS NOT NULL AND location_city != ''
            GROUP BY location_city
            ORDER BY AVG(salary_min) DESC
            LIMIT 5
        """).fetchall()

    print("\n" + "=" * 50)
    print(f"  Total postings loaded : {total:,}")
    print("=" * 50)

    print("\nTop 5 skills:")
    for skill, freq in skills:
        bar = "#" * min(int(freq / max(f for _, f in skills) * 30), 30)
        print(f"  {skill:<14} {freq:>5}  {bar}")

    print("\nTop 5 cities by median salary_min:")
    for city, salary in cities:
        sal_str = f"${salary:,.0f}" if salary is not None else "n/a"
        print(f"  {city:<22} {sal_str}")

    print("=" * 50 + "\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        run()
    else:
        postings = _load_most_recent_raw()
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        con = duckdb.connect(str(DB_PATH))
        try:
            create_jobs_table(con, postings)
            create_views(con)
            _print_summary(con)
        finally:
            con.close()
