# Data Provenance Note — MedFlow AI

## 1. Dataset Overview & Origin
This document establishes the lineage, licensing, coverage, and structural constraints of the four source CSV files located in `data/raw/` for the **MedFlow AI** graduation project (Egyptian pharmaceutical supply chain intelligence across Functions **A–D**):

| File Name | Domain Role | Rows × Columns | Primary Granularity | Date Coverage |
| :--- | :--- | :--- | :--- | :--- |
| `egypt_pharma_demand_sales.csv` | Historical dispensing, returns & net sales across healthcare facilities | 16,080 × 25 | `(date, facility_id, sku_id)` | `2025-01-01` to `2025-12-31` |
| `egypt_pharma_inventory_stock.csv` | Weekly regional warehouse stock positions, lead times & shortage risk labels | 14,060 × 28 | `(snapshot_date, warehouse_id, sku_id)` | `2025-01-01` to `2025-11-19` |
| `egypt_pharma_expiry_batches.csv` | Batch-level shelf-life tracking, FEFO ranking & expiry wastage exposure | 12,550 × 24 | `batch_id` | Snapshot as of `2025-12-31` (expiry `2025-07-01`–`2028-12-31`) |
| `egypt_pharma_external_factors.csv` | Governorate-level meteorological, calendar & epidemiological indices | 10,840 × 18 | `(date, governorate)` | `2025-01-01` to `2026-02-04` |

* **Origin & Generation Nature:** All four files are **100% synthetic domain-engineered datasets** modeled on the Egyptian pharmaceutical supply chain (27 Egyptian governorates, 79 active SKUs across major therapeutic categories, 64 healthcare facilities, and 8 regional distribution warehouses).
* **License & Usage Scope:** Internal educational/academic use under the **DEPI (Digital Egypt Pioneers Initiative) Graduation Project** repository (`ParmaFlow/Pharma_Flow_DEPI_Project`). Because the data is synthetic and contains no real patient PII or proprietary hospital records, it is safe for public/academic repository hosting and model prototyping, but **must not** be used to make real-world clinical or commercial procurement decisions without calibration on production ERP data.

---

## 2. Coverage & Temporal Alignment Gaps
1. **Inventory Truncation Window (`inventory_stock`):** Weekly stock snapshots end on **`2025-11-19`** (47 weekly snapshots), leaving a **42-day gap** at the end of Q4 2025 (`2025-11-20` to `2025-12-31`) where sales and external factors exist without corresponding warehouse stock snapshots.
2. **Post-2025 Exogenous Horizon (`external_factors`):** Daily external factors extend 35 days into 2026 (`2026-01-01` to `2026-02-04`), beyond the 2025 sales/inventory window (useful only for inference/forecasting demos, not supervised training).
3. **Static Expiry Snapshot (`expiry_batches`):** `expiry_batches` represents a single point-in-time snapshot (`days_to_expiry_as_of_2025_12_31`) rather than historical daily batch depletion logs.

---

## 3. Entity Granularity Mismatch
* Sales are recorded at the **64-facility level** across all **27 governorates**, whereas inventory and batch expiry are tracked at the **8-warehouse hub level** (`WH001`–`WH008` located in 8 hub governorates: Alexandria, Assiut, Cairo, Dakahlia, Giza, Ismailia, North Sinai, and Red Sea) with **no explicit warehouse-to-facility mapping table**.
* Cross-domain joins between sales and inventory/expiry must therefore be aggregated at the **governorate** or **national `sku_id`** level.

---

## 4. Known Quality Defects (Deferred to Data Audit)
Preliminary profiling identified exact duplicate records across all four files, injected missing values (`1.0%–1.5%`) in key numeric/categorical fields, and string whitespace inconsistencies in `governorate` (`external_factors`) and `warehouse_name` (`inventory_stock`) that must be cleaned prior to Pandera schema validation.
