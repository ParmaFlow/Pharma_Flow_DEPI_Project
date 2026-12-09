from pathlib import Path
import numpy as np
import pandas as pd


def resolve_data_dir() -> Path:
    for candidate in [Path("data/raw"), Path(".")]:
        if (candidate / "egypt_pharma_demand_sales.csv").exists():
            return candidate
    raise FileNotFoundError("CSV files not found in 'data/raw/' or current directory.")


def benford_mad(series: pd.Series) -> float:
    s = series.dropna()
    s = s[s > 0]
    first_digits = s.astype(str).str.lstrip("0.").str[0].astype(int)
    obs = first_digits.value_counts(normalize=True).reindex(range(1, 10), fill_value=0)
    exp = pd.Series({d: np.log10(1 + 1 / d) for d in range(1, 10)})
    return float(np.mean(np.abs(obs - exp)))


def run_audit() -> None:
    data_dir = resolve_data_dir()
    d_sales = pd.read_csv(data_dir / "egypt_pharma_demand_sales.csv")
    d_inv = pd.read_csv(data_dir / "egypt_pharma_inventory_stock.csv")
    d_exp = pd.read_csv(data_dir / "egypt_pharma_expiry_batches.csv")
    d_ext = pd.read_csv(data_dir / "egypt_pharma_external_factors.csv")

    tables = {
        "demand_sales": (d_sales, ["date", "facility_id", "sku_id"], "date"),
        "inventory_stock": (d_inv, ["snapshot_date", "warehouse_id", "sku_id"], "snapshot_date"),
        "expiry_batches": (d_exp, ["batch_id"], "expiry_date"),
        "external_factors": (d_ext, ["date", "governorate"], "date"),
    }

    print("=== 1. SHAPE, DATE RANGE & DUPLICATES ===")
    for name, (df, pk, date_col) in tables.items():
        dedup = df.drop_duplicates()
        valid_dates = df[date_col].dropna()
        print(
            f"{name}: shape={df.shape}, range=[{valid_dates.min()} .. {valid_dates.max()}], "
            f"exact_dups={df.duplicated().sum()}, pk_dups_post_dedup={dedup.duplicated(subset=pk).sum()}"
        )

    print("\n=== 2. SKU OVERLAP & CATALOG INTEGRITY ===")
    sku_sets = [set(df["sku_id"].dropna()) for df in (d_sales, d_inv, d_exp)]
    print(f"Common SKUs across sales/inv/expiry: {len(set.intersection(*sku_sets))}")

    print("\n=== 3. JOIN KEY INTEGRITY ===")
    s_clean = d_sales.drop_duplicates().copy()
    ext_clean = d_ext.copy()
    ext_clean["governorate"] = ext_clean["governorate"].str.strip()
    ext_clean = ext_clean.drop_duplicates(subset=["date", "governorate"])
    merged = s_clean.merge(ext_clean, on=["date", "governorate"], how="left", suffixes=("", "_ext"))
    print(f"Sales -> External Factors join match rate (post-strip): {merged['disease_alert_level'].notnull().mean()*100:.2f}%")
    print(f"External Factors dirty governorate rows: {(d_ext['governorate'] != d_ext['governorate'].str.strip()).sum()}")
    print(f"Inventory dirty warehouse_name rows: {(d_inv['warehouse_name'] != d_inv['warehouse_name'].str.strip()).sum()}")

    print("\n=== 4. MISSINGNESS SUMMARY ===")
    for name, (df, _, _) in tables.items():
        miss_cols = {c: f"{df[c].isnull().sum()} ({df[c].isnull().mean()*100:.2f}%)" for c in df.columns if df[c].isnull().any()}
        print(f"{name}: {miss_cols}")

    print("\n=== 5. REAL VS SYNTHETIC FORENSIC CHECKS ===")
    i_valid = d_inv.dropna(subset=["on_hand_units", "avg_daily_demand_30d"])
    inv_exact = (i_valid["available_units"] == (i_valid["on_hand_units"] - i_valid["reserved_units"] - i_valid["damaged_units"])).mean()
    e_valid = d_exp.dropna(subset=["expiry_date"])
    exp_exact = (e_valid["days_to_expiry_as_of_2025_12_31"] == (pd.to_datetime(e_valid["expiry_date"]) - pd.Timestamp("2025-12-31")).dt.days).mean()
    print(f"Inventory available_units exact identity: {inv_exact*100:.2f}%")
    print(f"Expiry days_to_expiry exact identity: {exp_exact*100:.2f}%")
    print(f"Benford MAD (net_sales_value_egp): {benford_mad(d_sales['net_sales_value_egp']):.4f}")

    print("\n=== 6. FUNCTION A-D FEASIBILITY METRICS ===")
    s_valid = s_clean.dropna(subset=["actual_demand_units"])
    print(f"Func A - Avg active days/SKU nationally: {s_valid.groupby('sku_id')['date'].nunique().mean():.1f}")
    print(f"Func A - Avg days per (facility, sku): {s_valid.groupby(['facility_id', 'sku_id'])['date'].count().mean():.1f}")
    print(f"Func B - Shortage risk dist (%): {d_inv['shortage_risk_level'].value_counts(normalize=True).mul(100).round(2).to_dict()}")
    e_dedup = d_exp.drop_duplicates()
    at_risk_val = e_dedup[e_dedup["batch_status"].isin(["expired", "near_expiry"])]["estimated_batch_value_egp"].sum()
    print(f"Func C - Expired + Near-Expiry value at risk: {at_risk_val:,.2f} EGP")
    for cat, idx_col in [("Cold & Flu", "flu_index"), ("Gastrointestinal", "gastroenteritis_index"), ("Rehydration", "gastroenteritis_index")]:
        sub = s_valid[s_valid["therapeutic_category"] == cat]
        print(f"Func D - Corr({cat}, {idx_col}): r = {sub['actual_demand_units'].corr(sub[idx_col]):.3f}")


if __name__ == "__main__":
    run_audit()
