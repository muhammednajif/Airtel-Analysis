"""Build data/network.db from the repository's raw CSVs when the database is absent (e.g. Streamlit Cloud)."""
import csv
import os
import sqlite3
import tempfile
from pathlib import Path

TABLES_DDL = """
CREATE TABLE circles (
    circle_id INTEGER,
    circle_name TEXT,
    region TEXT
);
CREATE TABLE plans (
    plan_id INTEGER,
    plan_name TEXT,
    plan_type TEXT,
    price_inr INTEGER,
    validity_days INTEGER,
    data_quota TEXT,
    daily_data_gb REAL,
    voice TEXT,
    sms_per_day INTEGER,
    ott_benefit TEXT,
    is_5g INTEGER
);
CREATE TABLE customers (
    customer_id INTEGER,
    activation_date TEXT,
    circle_id INTEGER,
    age_band TEXT,
    gender TEXT,
    device_type TEXT,
    os TEXT,
    acquisition_channel TEXT,
    connection_type TEXT,
    current_plan_id INTEGER,
    arpu_inr INTEGER,
    ab_group TEXT,
    is_churned INTEGER,
    churn_date TEXT
);
CREATE TABLE usage_daily (
    usage_id INTEGER,
    customer_id INTEGER,
    usage_date TEXT,
    data_mb REAL,
    voice_minutes INTEGER,
    sms_count INTEGER,
    is_roaming INTEGER
);
CREATE TABLE recharges (
    recharge_id INTEGER,
    customer_id INTEGER,
    recharge_date TEXT,
    amount_inr INTEGER,
    plan_id INTEGER,
    channel TEXT,
    txn_type TEXT
);
CREATE TABLE complaints (
    complaint_id INTEGER,
    customer_id INTEGER,
    complaint_date TEXT,
    category TEXT,
    channel TEXT,
    is_resolved INTEGER,
    resolution_days REAL
);
"""

POST_LOAD_SQL = """
CREATE INDEX ix_u_cust ON usage_daily(customer_id);
CREATE INDEX ix_u_date ON usage_daily(usage_date);
CREATE INDEX ix_r_cust ON recharges(customer_id);
CREATE INDEX ix_c_cust ON complaints(customer_id);
CREATE INDEX ix_cust_circle ON customers(circle_id);
CREATE INDEX ix_cust_plan ON customers(current_plan_id);

CREATE VIEW v_revenue_customer AS
SELECT c.customer_id,
       COALESCE(r.n_payments, 0) AS recharge_count,
       COALESCE(r.total_inr, 0) AS recharge_total_6m,
       ROUND(COALESCE(r.total_inr, 0) / 6.0, 2) AS actual_arpu_6m
FROM customers c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS n_payments, SUM(amount_inr) AS total_inr
    FROM recharges
    WHERE recharge_date BETWEEN '2025-01-01' AND '2025-06-30'
    GROUP BY customer_id
) r ON r.customer_id = c.customer_id;

CREATE VIEW v_usage_customer AS
SELECT c.customer_id,
       COALESCE(u.usage_days, 0) AS usage_days,
       COALESCE(u.total_mb, 0) AS total_data_mb,
       COALESCE(u.total_voice, 0) AS total_voice_min,
       COALESCE(u.total_sms, 0) AS total_sms,
       COALESCE(u.roaming_days, 0) AS roaming_days,
       ROUND(u.total_mb / u.usage_days, 2) AS mb_per_active_day,
       ROUND(COALESCE(u.total_mb, 0) / 181.0, 2) AS mb_per_observed_day,
       u.last_usage_date,
       CAST(julianday('2025-06-30') - julianday(u.last_usage_date) AS INT) AS recency_days
FROM customers c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS usage_days, SUM(data_mb) AS total_mb,
           SUM(voice_minutes) AS total_voice, SUM(sms_count) AS total_sms,
           SUM(is_roaming) AS roaming_days, MAX(usage_date) AS last_usage_date
    FROM usage_daily
    GROUP BY customer_id
) u ON u.customer_id = c.customer_id;

CREATE VIEW v_complaint_customer AS
SELECT c.customer_id,
       COALESCE(x.n_total, 0) AS complaint_count,
       COALESCE(x.n_open, 0) AS unresolved_count,
       COALESCE(x.n_closed, 0) AS resolved_count,
       x.avg_resolution_days
FROM customers c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS n_total,
           SUM(CASE WHEN is_resolved = 0 THEN 1 ELSE 0 END) AS n_open,
           SUM(CASE WHEN is_resolved = 1 THEN 1 ELSE 0 END) AS n_closed,
           ROUND(AVG(resolution_days), 2) AS avg_resolution_days
    FROM complaints
    GROUP BY customer_id
) x ON x.customer_id = c.customer_id;

CREATE VIEW v_plans_clean AS
SELECT plan_id, plan_name, plan_type, price_inr, validity_days, data_quota,
       CASE WHEN INSTR(data_quota, '/day') > 0 THEN 'per day'
            WHEN INSTR(data_quota, '/month') > 0 THEN 'per month' END AS quota_basis,
       CAST(SUBSTR(data_quota, 1, INSTR(data_quota, ' ') - 1) AS REAL) AS quota_gb,
       CASE WHEN INSTR(data_quota, '/day') > 0
            THEN CAST(SUBSTR(data_quota, 1, INSTR(data_quota, ' ') - 1) AS REAL) * 30
            ELSE CAST(SUBSTR(data_quota, 1, INSTR(data_quota, ' ') - 1) AS REAL) END AS monthly_gb,
       ott_benefit, is_5g
FROM plans;

CREATE VIEW v_usage_month AS
SELECT customer_id,
       strftime('%Y-%m', usage_date) AS month,
       COUNT(*) AS usage_days,
       SUM(data_mb) AS total_mb,
       SUM(voice_minutes) AS total_voice,
       SUM(is_roaming) AS roaming_days
FROM usage_daily
GROUP BY customer_id, strftime('%Y-%m', usage_date);

CREATE TABLE customer_features AS
SELECT c.customer_id, c.activation_date,
       CAST(julianday('2025-06-30') - julianday(c.activation_date) AS INT) AS tenure_days,
       CAST((julianday('2025-06-30') - julianday(c.activation_date)) / 365 AS INT) AS tenure_years,
       CAST(julianday(CASE WHEN c.churn_date < '2025-06-30' THEN c.churn_date ELSE '2025-06-30' END)
            - julianday(CASE WHEN c.activation_date > '2025-01-01' THEN c.activation_date ELSE '2025-01-01' END)
            AS INT) AS observed_days,
       ci.circle_name, ci.region, p.plan_name, p.plan_type, p.price_inr, p.validity_days, p.monthly_gb, p.quota_basis,
       c.age_band, c.gender, c.device_type, c.os, c.acquisition_channel, c.connection_type, c.ab_group,
       c.is_churned, c.churn_date,
       CAST(julianday(c.churn_date) - julianday(c.activation_date) AS INT) AS days_to_churn,
       u.usage_days, u.total_data_mb, u.total_voice_min, u.total_sms, u.roaming_days,
       u.mb_per_active_day, u.mb_per_observed_day, u.last_usage_date, u.recency_days,
       r.recharge_count, r.recharge_total_6m, r.actual_arpu_6m,
       c.arpu_inr AS stated_arpu,
       ROUND(c.arpu_inr - r.actual_arpu_6m, 2) AS arpu_gap,
       x.complaint_count, x.unresolved_count, x.resolved_count, x.avg_resolution_days
FROM customers c
JOIN circles ci ON ci.circle_id = c.circle_id
JOIN v_plans_clean p ON p.plan_id = c.current_plan_id
LEFT JOIN v_usage_customer u ON u.customer_id = c.customer_id
LEFT JOIN v_revenue_customer r ON r.customer_id = c.customer_id
LEFT JOIN v_complaint_customer x ON x.customer_id = c.customer_id;

CREATE TABLE validated_results (
    metric TEXT PRIMARY KEY,
    value REAL,
    p_value REAL,
    direction TEXT,
    note TEXT
);
INSERT INTO validated_results (metric, value, p_value, direction, note)
VALUES (
    'T3',
    19.4496,
    1.1203435859762342e-83,
    'B > A, one-tailed',
    'Welch t-test on May-Jun 2025 per-subscriber mean data_mb (n_A=9,247, n_B=9,201)'
);
"""

RAW_TABLES = ("circles", "plans", "customers", "usage_daily", "recharges", "complaints")


def _load_csv(con: sqlite3.Connection, table: str, csv_path: Path, batch_size: int = 50_000) -> None:
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        cols = next(reader)
        sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
        batch = []
        for row in reader:
            batch.append([None if v == "" else v for v in row])
            if len(batch) >= batch_size:
                con.executemany(sql, batch)
                batch.clear()
        if batch:
            con.executemany(sql, batch)


def _pick_writable_path(preferred: Path) -> Path:
    for candidate in (preferred, Path(tempfile.gettempdir()) / "airtel_network.db"):
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            probe = candidate.parent / ".write_probe"
            probe.touch()
            probe.unlink()
            return candidate
        except OSError:
            continue
    return preferred


def ensure_database(db_path: Path) -> Path:
    """Return an existing SQLite DB path, building it from data/raw/*.csv if missing."""
    if db_path.exists():
        return db_path

    fallback = Path(tempfile.gettempdir()) / "airtel_network.db"
    if fallback.exists():
        return fallback

    raw_dir = db_path.parent.parent.parent.parent / "data" / "raw"
    if not all((raw_dir / f"{t}.csv").exists() for t in RAW_TABLES):
        return db_path

    target = _pick_writable_path(db_path)
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".network_", suffix=".db.tmp", dir=str(target.parent))
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)

    try:
        con = sqlite3.connect(tmp_path)
        try:
            con.execute("PRAGMA journal_mode=OFF")
            con.execute("PRAGMA synchronous=OFF")
            con.executescript(TABLES_DDL)
            for table in RAW_TABLES:
                _load_csv(con, table, raw_dir / f"{table}.csv")
            con.executescript(POST_LOAD_SQL)
            con.commit()
        finally:
            con.close()
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return target
