# Sales Analytics Dashboard (Python, PostgreSQL, Excel & Power BI)

An end-to-end multi-channel retail sales analytics and reconciliation pipeline modeled around Kenyan regional operations (Nairobi, Mombasa, Kisumu, Nakuru, Eldoret, and Kiambu), built with **Python**, **PostgreSQL 18**, **Excel (`openpyxl`)**, and **Power BI Desktop**.

## Architecture & Data Flow
1. **PostgreSQL Star Schema (`sales_db` / `retail_sales`):**
   - Dimensions: `dim_stores`, `dim_products`, `dim_customers`
   - Facts: `fact_sales`, `fact_returns`
   - Reporting Views: `vw_sales_performance`, `vw_monthly_reconciliation`
2. **Synthetic Generation & Load (`src/01_generate_sales_data.py`):**
   - Generates **50,000** sales orders and **2,963** return records (~5.93% return rate) across `Retail`, `Wholesale`, `Distributor`, and `Online` channels.
   - Loads tables idempotently into `retail_sales` and exports the reconciliation workbook.
3. **Excel Reconciliation Audit (`excel/sales_reconciliation_audit.xlsx`):**
   - Sheets: `Executive_Summary`, `Monthly_Reconciliation`, `Variance_Audit`, `Top_SKUs`
   - Verified **zero variance** (`0.00` max difference across `net_check_diff` and `realized_check_diff` across 184 monthly/regional/channel groups).
4. **Power BI Command Center (`powerbi/sales_command_center.pbix`):**
   - Styled with an **Obsidian Gold** theme (`powerbi/obsidian_gold_theme.json`: `#0A0A0C` canvas, `#141417` cards, `#F5B700` gold accents, `#D95D1E` rust/amber highlights) and centralized `_Measures` DAX calculations.

## Verified Reconciliation Totals
| Metric | Value (KSh) |
| :--- | ---: |
| Total Orders | 50,000 |
| Gross Sales | 599,642,100.00 |
| Discounts | 43,309,168.77 |
| Net Sales | 556,332,931.23 |
| Returns | 26,319,851.66 |
| Realized Revenue | 530,013,079.57 |
| COGS | 417,025,200.00 |
| Gross Margin After Returns | 112,987,879.57 |

## Dashboard Pages
- **Page 1 - Executive Sales Overview:** Top-line KPI cards, monthly revenue vs. gross margin trend, and regional/channel breakdown with cross-filtering.
  ![Executive Sales Overview](docs/page1_executive_overview.png)
- **Page 2 - Product & Regional Profitability:** Slicers (`region`, `channel`, `category`, `segment`), SKU profitability matrix, and return-reason breakdown.
  ![Product & Regional Profitability](docs/page2_product_regional_profitability.png)
- **Page 3 - Gross-to-Net Reconciliation:** Monthly reconciliation table, slicers, and bridge KPIs aligned to `excel/sales_reconciliation_audit.xlsx`.
  ![Gross-to-Net Reconciliation](docs/page3_gross_to_net_reconciliation.png)

## Quick Runbook
1. Create schema:
   `psql -h 127.0.0.1 -U sales_user -d sales_db -W -v ON_ERROR_STOP=1 -f sql\01_create_schema.sql`
2. Generate data, load PostgreSQL, and export Excel audit workbook:
   `.venv\Scripts\python.exe src\01_generate_sales_data.py`