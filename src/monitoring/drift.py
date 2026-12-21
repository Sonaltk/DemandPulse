import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from src.training.features import build_features, select_skus

DRIFT_FEATURES = ["units", "roll_mean_8", "roll_std_4", "active_rate_8", "price_lag_1", "trend_4_vs_26"]
CURRENT_WEEKS = 4
PSI_THRESHOLD = 0.2

PSI_WARN = 0.1
PSI_DRIFT = 0.2


def status_for(score: float) -> str:
    return "drift" if score > PSI_DRIFT else "warn" if score > PSI_WARN else "ok"

def psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    """Population Stability Index between two samples."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:  # almost constant feature, nothing to compare
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    ref_share = np.histogram(reference, edges)[0] / len(reference)
    cur_share = np.histogram(current, edges)[0] / len(current)
    ref_share = np.clip(ref_share, 1e-4, None)  # avoid log(0)
    cur_share = np.clip(cur_share, 1e-4, None)
    return float(np.sum((cur_share - ref_share) * np.log(cur_share / ref_share)))


def compute_drift(weekly: pd.DataFrame) -> pd.DataFrame:
    """Compare the latest weeks of data with everything before them."""
    w = weekly.copy()
    w["week_start"] = pd.to_datetime(w["week_start"])
    w = w[w["stock_code"].isin(select_skus(w))]
    feats = build_features(w)

    last = feats["week_start"].max()
    cutoff = last - pd.Timedelta(weeks=CURRENT_WEEKS - 1)
    cur = feats[feats["week_start"] >= cutoff]
    ref = feats[feats["week_start"] < cutoff]

    rows = []
    for col in DRIFT_FEATURES:
        r, c = ref[col].dropna(), cur[col].dropna()
        score = psi(r, c)
        rows.append({
            "data_through": last.date(),
            "feature": col,
            "psi": round(score, 4),
            "ks_stat": round(float(ks_2samp(r, c).statistic), 4),
            "status": status_for(score),
            "n_reference": len(r),
            "n_current": len(c),
        })
    return pd.DataFrame(rows)


from pathlib import Path

SCHEMA_SQL = Path(__file__).resolve().parents[1] / "database" / "schema_forecast.sql"


def save_drift(df: pd.DataFrame, run_id: str) -> None:
    from psycopg2.extras import execute_values
    from src.database.postgres_client import get_postgres_connection

    rows = [
        (str(r.data_through), r.feature, r.psi, r.ks_stat, r.status,
         int(r.n_reference), int(r.n_current), run_id)
        for r in df.itertuples()
    ]
    conn = get_postgres_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL.read_text())
            execute_values(cur, """
                INSERT INTO drift_metrics
                    (data_through, feature, psi, ks_stat, status, n_reference, n_current, run_id)
                VALUES %s
                ON CONFLICT (data_through, feature) DO UPDATE SET
                    psi = EXCLUDED.psi, ks_stat = EXCLUDED.ks_stat, status = EXCLUDED.status,
                    n_reference = EXCLUDED.n_reference, n_current = EXCLUDED.n_current,
                    run_id = EXCLUDED.run_id, created_at = now()
            """, rows)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def backfill(weekly_path: str, first: str, last: str, run_id: str = "backfill") -> int:
    """Compute drift as of each week between first and last (Mondays)."""
    w = pd.read_parquet(weekly_path)
    w["week_start"] = pd.to_datetime(w["week_start"])
    n = 0
    for d in pd.date_range(first, last, freq="7D"):
        save_drift(compute_drift(w[w["week_start"] <= d]), run_id)
        n += 1
    return n