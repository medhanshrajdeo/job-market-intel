from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "jobs.db"

st.set_page_config(
    page_title="Job Market Intelligence",
    page_icon="📊",
    layout="wide",
)

GITHUB_URL = "https://github.com/medhanshrajdeo/job-market-intel"


# ── data access ───────────────────────────────────────────────────────────────

@st.cache_resource
def _get_connection():
    return duckdb.connect(str(DB_PATH), read_only=True)


@st.cache_data(ttl=300)
def query_skills() -> pd.DataFrame:
    return _get_connection().execute(
        "SELECT skill, frequency FROM skills_frequency ORDER BY frequency DESC LIMIT 15"
    ).df()


@st.cache_data(ttl=300)
def query_salaries() -> pd.DataFrame:
    return _get_connection().execute(
        """
        SELECT
            location_city                   AS City,
            posting_count                   AS "# Postings",
            ROUND(median_salary_min, 0)     AS median_salary_min,
            ROUND(median_salary_max, 0)     AS median_salary_max
        FROM salary_by_city
        ORDER BY median_salary_max DESC
        """
    ).df()


@st.cache_data(ttl=300)
def query_demand() -> pd.DataFrame:
    return _get_connection().execute(
        "SELECT role_bucket AS Role, posting_count AS Postings FROM demand_by_role"
    ).df()


@st.cache_data(ttl=300)
def query_top_titles() -> pd.DataFrame:
    return _get_connection().execute(
        "SELECT title AS Title, posting_count AS Postings FROM top_titles LIMIT 20"
    ).df()


@st.cache_data(ttl=300)
def query_remote() -> pd.DataFrame:
    return _get_connection().execute(
        "SELECT work_type AS Type, posting_count AS Count FROM remote_ratio"
    ).df()


@st.cache_data(ttl=300)
def query_meta() -> tuple[int, str]:
    con = _get_connection()
    total = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    last = con.execute("SELECT MAX(created) FROM jobs").fetchone()[0]
    return total, (last[:10] if last else "—")


@st.cache_data(ttl=300)
def query_insights() -> dict:
    con = _get_connection()

    row = con.execute(
        "SELECT skill, frequency FROM skills_frequency ORDER BY frequency DESC LIMIT 1"
    ).fetchone()
    top_skill, top_skill_n = row if row else ("—", 0)

    total = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    remote_n = con.execute(
        "SELECT posting_count FROM remote_ratio WHERE work_type = 'Remote / Hybrid'"
    ).fetchone()
    remote_pct = round(100 * (remote_n[0] / total), 1) if remote_n and total else 0

    city_row = con.execute(
        "SELECT location_city, ROUND(median_salary_min, 0) FROM salary_by_city ORDER BY median_salary_min DESC LIMIT 1"
    ).fetchone()
    top_city, top_city_sal = city_row if city_row else ("—", 0)

    role_row = con.execute(
        "SELECT role_bucket, posting_count FROM demand_by_role WHERE role_bucket != 'other' ORDER BY posting_count DESC LIMIT 1"
    ).fetchone()
    top_role, top_role_n = role_row if role_row else ("—", 0)

    return {
        "top_skill": top_skill,
        "top_skill_n": top_skill_n,
        "remote_pct": remote_pct,
        "top_city": top_city,
        "top_city_sal": top_city_sal,
        "top_role": top_role,
        "top_role_n": top_role_n,
        "total": total,
    }


# ── sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar():
    st.sidebar.title("Job Market Intelligence")

    total, last_updated = query_meta()
    st.sidebar.metric("Total postings", f"{total:,}")
    st.sidebar.metric("Last updated", last_updated)

    with st.sidebar.expander("How this works"):
        st.markdown(
            f"""
**Data source**
Job postings are fetched weekly from the [Adzuna API](https://developer.adzuna.com/)
across all 50 US states for four roles:
*Data Engineer, Data Analyst, Analytics Engineer, MIS Analyst.*

**Methodology**
- Raw JSON is saved to `data/raw/` with a UTC timestamp.
- Postings are deduplicated by ID and loaded into a local [DuckDB](https://duckdb.org/) database.
- Skills are detected by keyword search in the job description.
- Salary medians are calculated per city for cities with 10+ postings.
- Remote/hybrid detection searches description text for the words *remote* or *hybrid*.
- Role buckets are assigned by matching job title patterns.

**Pipeline**
Automated via GitHub Actions every Monday 09:00 UTC,
and orchestrated locally with Apache Airflow.

**Source code**
[github.com/medhanshrajdeo/job-market-intel]({GITHUB_URL})
            """
        )


# ── KPI row ───────────────────────────────────────────────────────────────────

def render_kpi_row():
    ins = query_insights()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Most demanded skill", ins["top_skill"].title(),
              f"{ins['top_skill_n']:,} postings")
    c2.metric("Remote / Hybrid share", f"{ins['remote_pct']}%",
              "of all postings")
    c3.metric("Highest-paying city", ins["top_city"],
              f"${ins['top_city_sal']:,.0f} median min")
    c4.metric("Hottest role", ins["top_role"].title(),
              f"{ins['top_role_n']:,} postings")
    st.divider()


# ── tabs ──────────────────────────────────────────────────────────────────────

def tab_skills():
    st.header("Top Skills in Demand")

    df = query_skills()
    if df.empty:
        st.info("No data available yet. Run the pipeline first.")
        return

    ins = query_insights()
    total = ins["total"]
    top3 = df.head(3)
    top3_share = round(100 * top3["frequency"].sum() / total, 1)
    cloud_skills = ["aws", "azure", "gcp"]
    cloud_n = df[df["skill"].isin(cloud_skills)]["frequency"].sum()
    cloud_share = round(100 * cloud_n / total, 1)

    c1, c2 = st.columns(2)
    c1.info(f"**Top 3 skills** ({', '.join(top3['skill'].str.title())}) appear in **{top3_share}%** of all postings.")
    c2.info(f"**Cloud skills** (AWS + Azure + GCP) are mentioned in **{cloud_share}%** of postings — fluency in at least one is near-mandatory.")

    df_plot = df.sort_values("frequency", ascending=True)
    fig = px.bar(
        df_plot,
        x="frequency",
        y="skill",
        orientation="h",
        color="frequency",
        color_continuous_scale="Blues",
        labels={"frequency": "# Postings mentioning skill", "skill": ""},
        text="frequency",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        coloraxis_showscale=False,
        margin=dict(l=0, r=50, t=20, b=0),
        yaxis=dict(tickfont=dict(size=13)),
        height=480,
    )
    st.plotly_chart(fig, width="stretch")


def tab_salaries():
    st.header("Median Salaries by City")
    st.caption("Filtered to cities with 10+ postings that include salary data.")

    df = query_salaries()
    if df.empty:
        st.info("No salary data available yet. Need 10+ postings per city.")
        return

    top_sal = df["median_salary_max"].iloc[0]
    median_sal = df["median_salary_max"].median()
    premium_pct = round(100 * (top_sal - median_sal) / median_sal, 0)
    top_city = df["City"].iloc[0]
    cities_over_100k = int((df["median_salary_min"] >= 100_000).sum())

    c1, c2 = st.columns(2)
    c1.info(f"**{top_city}** pays **{premium_pct:.0f}% above** the median city — top markets command a serious premium.")
    c2.info(f"**{cities_over_100k} cities** offer a median minimum salary above $100k.")

    st.dataframe(
        df,
        width="stretch",
        hide_index=True,
        column_config={
            "City": st.column_config.TextColumn("City"),
            "# Postings": st.column_config.NumberColumn("# Postings", format="%d"),
            "median_salary_min": st.column_config.NumberColumn(
                "Median Min", format="$%,.0f"
            ),
            "median_salary_max": st.column_config.NumberColumn(
                "Median Max", format="$%,.0f"
            ),
        },
    )


def tab_demand():
    st.header("Posting Volume by Role")

    df = query_demand()
    if df.empty:
        st.info("No demand data available yet.")
        return

    # insight: DE vs DA ratio
    de_n = df.loc[df["Role"] == "data engineer", "Postings"]
    da_n = df.loc[df["Role"] == "data analyst", "Postings"]
    de_n = int(de_n.iloc[0]) if not de_n.empty else 0
    da_n = int(da_n.iloc[0]) if not da_n.empty else 0
    ratio = round(de_n / da_n, 1) if da_n else "—"

    other_n = int(df.loc[df["Role"] == "other", "Postings"].sum()) if "other" in df["Role"].values else 0
    other_pct = round(100 * other_n / df["Postings"].sum(), 0)

    c1, c2 = st.columns(2)
    if de_n and da_n:
        c1.info(f"**Data Engineer** roles outnumber **Data Analyst** roles by **{ratio}×** — engineering skills are in higher demand right now.")
    c2.info(f"**{other_pct:.0f}%** of results are unclassified — Adzuna searches descriptions, not just titles, so tangentially related roles appear. See 'Top actual titles' below.")

    df_plot = df[df["Role"] != "other"].sort_values("Postings", ascending=False)
    fig = px.bar(
        df_plot,
        x="Role",
        y="Postings",
        color="Postings",
        color_continuous_scale="Blues",
        text="Postings",
        labels={"Postings": "# Postings", "Role": ""},
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        coloraxis_showscale=False,
        margin=dict(t=20, b=60),
        xaxis=dict(tickfont=dict(size=13)),
        height=400,
    )
    st.plotly_chart(fig, width="stretch")

    with st.expander("Top actual job titles in the dataset (unfiltered)"):
        titles_df = query_top_titles()
        if not titles_df.empty:
            fig2 = px.bar(
                titles_df.sort_values("Postings", ascending=True).tail(15),
                x="Postings",
                y="Title",
                orientation="h",
                color="Postings",
                color_continuous_scale="Blues",
                text="Postings",
            )
            fig2.update_traces(textposition="outside")
            fig2.update_layout(
                coloraxis_showscale=False,
                margin=dict(l=0, r=50, t=10, b=0),
                yaxis=dict(tickfont=dict(size=12)),
                height=480,
            )
            st.plotly_chart(fig2, width="stretch")


def tab_remote():
    st.header("Remote / Hybrid vs On-site")

    df = query_remote()
    if df.empty:
        st.info("No remote data available yet.")
        return

    remote_row = df[df["Type"] == "Remote / Hybrid"]
    remote_n = int(remote_row["Count"].iloc[0]) if not remote_row.empty else 0
    total = int(df["Count"].sum())
    remote_pct = round(100 * remote_n / total, 1) if total else 0

    if remote_pct >= 50:
        msg = f"**{remote_pct}%** of postings mention remote or hybrid work — the majority of data roles still offer location flexibility."
    else:
        msg = f"**{remote_pct}%** of postings mention remote or hybrid work. On-site roles dominate, but flexibility remains common in data fields."

    st.info(msg)

    fig = px.pie(
        df,
        names="Type",
        values="Count",
        hole=0.45,
        color_discrete_sequence=px.colors.sequential.Blues_r[:2],
    )
    fig.update_traces(textinfo="percent+label", textfont_size=14)
    fig.update_layout(margin=dict(t=20))
    st.plotly_chart(fig, width="stretch")


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    if not DB_PATH.exists():
        st.title("Job Market Intelligence")
        st.info(
            "No data yet. Run the pipeline first:\n\n"
            "```bash\n"
            "python src/ingestion/adzuna_client.py\n"
            "python src/transform/jobs.py\n"
            "```"
        )
        st.stop()

    render_sidebar()
    render_kpi_row()

    tab1, tab2, tab3, tab4 = st.tabs(["Skills", "Salaries", "Demand", "Remote"])
    with tab1:
        tab_skills()
    with tab2:
        tab_salaries()
    with tab3:
        tab_demand()
    with tab4:
        tab_remote()


if __name__ == "__main__":
    main()
