# Data Audit & Feasibility Report (Functions A–D) — MedFlow AI

## 1. Executive Verdict: Real vs. Synthetic Forensic Proof
All four datasets are **100% synthetic** (domain-engineered benchmarks for the Egyptian pharmaceutical supply chain). Statistical and structural forensic checks confirm synthetic generation:
* **Deterministic Algebraic Identities (100% Exact):**
  * `inventory_stock`: `available_units == on_hand_units - reserved_units - damaged_units` holds for **100.00%** of complete rows (`max abs diff = 0.0`), and `stock_cover_days == available_units / avg_daily_demand_30d` holds for **100.00%** of rows (within rounding `< 0.15`).
  * `expiry_batches`: `days_to_expiry_as_of_2025_12_31 == (expiry_date - 2025-12-31)` holds with **0 days error (100.00%)**.
* **Benford's Law First-Digit Nonconformity:** `net_sales_value_egp` yields a Mean Absolute Deviation (**MAD = 0.0317**, well above the `0.015` forensic nonconformity threshold; leading digit `1` occurs only `19.3%` vs. Benford's expected `30.1%`).
* **Synthetic Sampling & Defect Injection Patterns:** Sequential zero-padded IDs (`SKU001`–`SKU079`, `FAC001`–`FAC064`, `WH001`–`WH008`, `BATCH000001`–`BATCH012500`), exact 7-day inventory snapshots, uniform missingness injection (`1.0%–1.5%`), and injected exact duplicate records across all tables.

---

## 2. Dataset Granularity, Date Range & History Length

| Dataset | Rows × Cols | Natural Granularity (Primary Key) | Date Range | History Length & Cadence |
| :--- | :--- | :--- | :--- | :--- |
| `egypt_pharma_demand_sales.csv` | 16,080 × 25 | Daily × Facility × SKU (`date`, `facility_id`, `sku_id`) | `2025-01-01` to `2025-12-31` | **365 days** (avg **153.6 active days/SKU** nationally; sparse **3.3 days** per `(facility, sku)` pair) |
| `egypt_pharma_inventory_stock.csv` | 14,060 × 28 | Weekly × Warehouse × SKU (`snapshot_date`, `warehouse_id`, `sku_id`) | `2025-01-01` to `2025-11-19` | **47 weekly snapshots** (exact 7-day cadence; median **22 snapshots** per `(warehouse, sku)`) |
| `egypt_pharma_expiry_batches.csv` | 12,550 × 24 | Batch Lot × Warehouse (`batch_id`) | Receipts: `2024-07-01`–`2026-01-01`<br>Expiry: `2025-07-01`–`2028-12-31` | **Single point-in-time snapshot** anchored at `2025-12-31` |
| `egypt_pharma_external_factors.csv` | 10,840 × 18 | Daily × Governorate (`date`, `governorate`) | `2025-01-01` to `2026-02-04` | **400 days** (365 days overlapping 2025 + 35-day 2026 forecast horizon) |

---

## 3. SKU Count & Join Key Integrity

### A. SKU Catalog Audit (`sku_id`)
* **Unique SKU Count:** **79 active SKUs** (`SKU001` to `SKU079`; `SKU080` is absent) with **100% overlap (79/79)** across `demand_sales`, `inventory_stock`, and `expiry_batches`.
* **Attribute Consistency:** `brand_name`, `dosage_form`, `strength`, `manufacturer`, and `cold_chain_flag` match **100% (0 mismatches)** across all tables. One minor discrepancy exists in `generic_name` for 1 SKU between `demand_sales` and the warehouse tables (must be standardized via a master SKU lookup).

### B. Cross-Table Join Keys & Required Hygiene Fixes
1. **`(date, governorate)` [`demand_sales` ⋈ `external_factors`]:**
   * **Raw match rate:** `99.16%` due to **trailing/leading whitespace** in `external_factors.governorate` (`30` dirty rows, e.g., `' Cairo'` appears as a 28th governorate).
   * **Post-`.str.strip()` match rate:** **99.81%** across all **27 Egyptian governorates** (the remaining `0.19%` corresponds to rows where `avg_temp_c` / `flu_index` are `NaN`).
2. **`(warehouse_id, sku_id)` [`inventory_stock` ⋈ `expiry_batches`]:**
   * **100% key overlap** across all **8 warehouses** (`WH001`–`WH008`) and **79 SKUs**.
   * **Cleaning note:** `inventory_stock.warehouse_name` has trailing whitespace on `20` rows; join strictly on `warehouse_id` and strip strings.
3. **Facility-to-Warehouse Granularity Gap:**
   * `demand_sales` operates at **64 facilities** across 27 governorates, whereas `inventory_stock` and `expiry_batches` operate at **8 regional warehouses** across 8 governorates with no bridge table. Cross-domain joins must aggregate demand at the **governorate** or **national `sku_id`** level.

---

## 4. Missingness & Duplicate Audit

| Dataset | Exact Duplicate Rows | Primary Key Duplicates (Post-Dedup) | Columns with Missing Values (`NaN`) | Total Rows with ≥1 `NaN` |
| :--- | :--- | :--- | :--- | :--- |
| `demand_sales` | **80** (`0.50%`) | 69 | `actual_demand_units`: **240** (`1.49%`)<br>`unit_price_egp`: **160** (`1.00%`)<br>`brand_name`: **160** (`1.00%`) | **552** (`3.43%`) |
| `inventory_stock` | **58** (`0.41%`) | 2 | `on_hand_units`: **175** (`1.24%`)<br>`avg_daily_demand_30d`: **175** (`1.24%`) | **346** (`2.46%`) |
| `expiry_batches` | **50** (`0.40%`) | 0 | `expiry_date`: **125** (`1.00%`)<br>`remaining_qty`: **125** (`1.00%`) | **248** (`1.98%`) |
| `external_factors` | **39** (`0.36%`) | 0 (post-strip) | `avg_temp_c`: **72** (`0.66%`)<br>`humidity_pct`: **72** (`0.66%`)<br>`flu_index`: **72** (`0.66%`) | **72** (`0.66%`) |

* **Recoverable Missingness:** `inventory_stock.on_hand_units` can be deterministically reconstructed as `available_units + reserved_units + damaged_units`; `demand_sales.brand_name` and `unit_price_egp` can be imputed from the SKU catalog; `expiry_batches.expiry_date` can be reconstructed as `2025-12-31 + days_to_expiry_as_of_2025_12_31`.

---

## 5. Feasibility Assessment for Functions A–D

| Function | Core Objective | Target & Features | Feasibility Verdict | Key Constraints & Modeling Guidance |
| :--- | :--- | :--- | :--- | :--- |
| **A: Demand Forecasting** | Predict short-term SKU demand across regions/channels | Target: `actual_demand_units` (or `dispensed_units`)<br>Features: lags, calendar flags, therapeutic category, epidemiological indices | **HIGH** (at National/Category or Governorate-Weekly level)<br>**LOW** at raw `(facility_id, sku_id)` daily level | Individual `(facility, sku)` pairs average only **3.3 observations/year** (too sparse). Aggregate to **National Daily SKU** (avg 153.6 days/SKU) or **Governorate-Weekly SKU** (`14,735` series rows) for stable forecasting. |
| **B: Inventory & Shortage Risk** | Flag stockout risk & optimize reorder triggers | Target: `shortage_risk_level` (`low`: `72.23%`, `medium`: `24.09%`, `high`: `3.68%`)<br>Features: `stock_cover_days`, `lead_time_days`, `reorder_point_units`, `available_units` | **HIGH** (with leakage warning) | `available_units <= reorder_point_units` separates `low` from `medium/high` risk almost deterministically (`99.4%` alignment). Exclude `stock_cover_days` / `reorder_point_units` if training a predictive classifier, or use them as rule-based baselines. |
| **C: Expiry & FEFO Wastage Risk** | Prioritize at-risk batches & minimize expiry write-offs (`12.10M EGP` currently expired/near-expiry) | Targets: `batch_status` (`usable`: `85.78%`, `near_expiry`: `7.57%`, `expired`: `5.91%`, `quarantine`: `0.74%`) & `expiry_risk_level` (`low`: `83.76%`, `medium`: `5.28%`, `high`: `10.96%`) | **HIGH** (for FEFO ranking & projected depletion)<br>**TRIVIAL** if using raw `days_to_expiry` directly | `batch_status` and `expiry_risk_level` are deterministic buckets of `days_to_expiry` (`≤0` expired, `1–90` near_expiry; `≤60` high risk, `61–120` medium). Real value comes from combining `remaining_qty` + `days_to_expiry` with **Function A's demand velocity** to flag batches that will not sell out before expiry. |
| **D: External Factors & Outbreak Signals** | Quantify weather, holiday & disease impact on demand | Features: `flu_index`, `gastroenteritis_index`, `allergy_index`, `ramadan_flag`, `promotion_flag`, `disease_alert_level` | **MODERATE–HIGH** (Category-Specific) | Global correlation with total demand is near zero (`|r| < 0.07`), but **therapeutic-category signals are strong**: `Cold & Flu` correlates with `flu_index` (`r = +0.400`), and `Gastrointestinal` / `Rehydration` correlate with `gastroenteritis_index` (`r = +0.378` / `+0.373`). Model interaction terms (`category × disease_index`) rather than global main effects. |
