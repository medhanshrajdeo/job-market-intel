-- ============================================================
-- jobs table
-- ============================================================
CREATE TABLE IF NOT EXISTS jobs (
    id             VARCHAR PRIMARY KEY,
    title          VARCHAR,
    company        VARCHAR,
    location_city  VARCHAR,
    location_state VARCHAR,
    salary_min     DOUBLE,
    salary_max     DOUBLE,
    description    VARCHAR,
    created        VARCHAR,
    redirect_url   VARCHAR,
    category       VARCHAR
);

-- ============================================================
-- View 1: skill keyword frequency across all postings
-- ============================================================
CREATE OR REPLACE VIEW skills_frequency AS
    SELECT 'python'      AS skill, SUM(CASE WHEN lower(description) LIKE '%python%'      THEN 1 ELSE 0 END) AS frequency FROM jobs
    UNION ALL
    SELECT 'sql',                  SUM(CASE WHEN lower(description) LIKE '%sql%'         THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'dbt',                  SUM(CASE WHEN lower(description) LIKE '%dbt%'         THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'airflow',              SUM(CASE WHEN lower(description) LIKE '%airflow%'     THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'spark',                SUM(CASE WHEN lower(description) LIKE '%spark%'       THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'kafka',                SUM(CASE WHEN lower(description) LIKE '%kafka%'       THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'duckdb',               SUM(CASE WHEN lower(description) LIKE '%duckdb%'      THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'snowflake',            SUM(CASE WHEN lower(description) LIKE '%snowflake%'   THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'databricks',           SUM(CASE WHEN lower(description) LIKE '%databricks%'  THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'tableau',              SUM(CASE WHEN lower(description) LIKE '%tableau%'     THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'power bi',             SUM(CASE WHEN lower(description) LIKE '%power bi%'    THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'aws',                  SUM(CASE WHEN lower(description) LIKE '%aws%'         THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'azure',                SUM(CASE WHEN lower(description) LIKE '%azure%'       THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'gcp',                  SUM(CASE WHEN lower(description) LIKE '%gcp%'         THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'docker',               SUM(CASE WHEN lower(description) LIKE '%docker%'      THEN 1 ELSE 0 END) FROM jobs
    UNION ALL
    SELECT 'kubernetes',           SUM(CASE WHEN lower(description) LIKE '%kubernetes%'  THEN 1 ELSE 0 END) FROM jobs
ORDER BY frequency DESC;

-- ============================================================
-- View 2: median salaries grouped by city (10+ postings)
-- ============================================================
CREATE OR REPLACE VIEW salary_by_city AS
SELECT
    location_city,
    COUNT(*)           AS posting_count,
    MEDIAN(salary_min) AS median_salary_min,
    MEDIAN(salary_max) AS median_salary_max
FROM jobs
WHERE salary_min IS NOT NULL
  AND salary_max IS NOT NULL
  AND location_city != ''
GROUP BY location_city
HAVING COUNT(*) >= 10
ORDER BY median_salary_max DESC;

-- ============================================================
-- View 3: posting count by normalised role bucket
-- ============================================================
CREATE OR REPLACE VIEW demand_by_role AS
SELECT
    CASE
        WHEN lower(title) LIKE '%data engineer%'       THEN 'data engineer'
        WHEN lower(title) LIKE '%data engineering%'    THEN 'data engineer'
        WHEN lower(title) LIKE '%data analyst%'        THEN 'data analyst'
        WHEN lower(title) LIKE '%data analysis%'       THEN 'data analyst'
        WHEN lower(title) LIKE '%analytics analyst%'   THEN 'data analyst'
        WHEN lower(title) LIKE '%analytics engineer%'  THEN 'analytics engineer'
        WHEN lower(title) LIKE '%mis analyst%'         THEN 'mis analyst'
        WHEN lower(title) LIKE '%management information%' THEN 'mis analyst'
        ELSE 'other'
    END AS role_bucket,
    COUNT(*) AS posting_count
FROM jobs
GROUP BY role_bucket
ORDER BY posting_count DESC;

-- ============================================================
-- View 4: remote / hybrid vs on-site ratio
-- ============================================================
CREATE OR REPLACE VIEW remote_ratio AS
SELECT
    CASE
        WHEN lower(description) LIKE '%remote%'
          OR lower(description) LIKE '%hybrid%'
        THEN 'Remote / Hybrid'
        ELSE 'On-site'
    END AS work_type,
    COUNT(*) AS posting_count
FROM jobs
GROUP BY work_type;
