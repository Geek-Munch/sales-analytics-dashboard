import os
from datetime import timedelta
import numpy as np
import pandas as pd
from faker import Faker
from sqlalchemy import create_engine, text

DB_URL = os.getenv(
    "SALES_DB_URL",
    "postgresql+psycopg2://sales_user:sales_local_dev@127.0.0.1:5432/sales_db",
)

SEED = 42
N_ORDERS = 50_000


def build_dimensions(rng: np.random.Generator, fake: Faker):
    stores = pd.DataFrame([
        ("ST-01", "Nairobi CBD Flagship", "Nairobi", "Retail"),
        ("ST-02", "Westlands Express", "Nairobi", "Retail"),
        ("ST-03", "Industrial Area Hub", "Nairobi", "Wholesale"),
        ("ST-04", "Nyali Coastal Store", "Mombasa", "Retail"),
        ("ST-05", "Changamwe Depot", "Mombasa", "Distributor"),
        ("ST-06", "Lakeside Branch", "Kisumu", "Retail"),
        ("ST-07", "Rift Valley Store", "Nakuru", "Retail"),
        ("ST-08", "Eldoret Trade Centre", "Eldoret", "Wholesale"),
        ("ST-09", "Thika Road Outlet", "Kiambu", "Online"),
    ], columns=["store_id", "store_name", "region", "channel"])

    products = pd.DataFrame([
        ("PR-01", "Unga Maize Meal 2kg", "FMCG", 145.0, 195.0),
        ("PR-02", "Cooking Oil 2L", "FMCG", 490.0, 620.0),
        ("PR-03", "AA Tea Leaves 500g", "FMCG", 260.0, 345.0),
        ("PR-04", "Sugar 2kg", "FMCG", 250.0, 320.0),
        ("PR-05", "Detergent Powder 1kg", "Home Care", 180.0, 250.0),
        ("PR-06", "Bar Soap Carton (24)", "Home Care", 1650.0, 2150.0),
        ("PR-07", "LED Bulb 12W Pack", "Electronics", 320.0, 520.0),
        ("PR-08", "Power Bank 20000mAh", "Electronics", 1850.0, 2890.0),
        ("PR-09", "Solar Desk Lamp", "Electronics", 1100.0, 1690.0),
        ("PR-10", "Bottled Water Crate (12)", "Beverages", 420.0, 600.0),
    ], columns=["product_id", "product_name", "category", "unit_cost", "unit_price"])

    cities = ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret", "Kiambu"]
    segments = ["Consumer", "SME", "Corporate"]
    n_customers = 2_500
    customers = pd.DataFrame({
        "customer_id": [f"CU-{i:05d}" for i in range(1, n_customers + 1)],
        "customer_name": [fake.name() for _ in range(n_customers)],
        "segment": rng.choice(segments, size=n_customers, p=[0.62, 0.26, 0.12]),
        "city": rng.choice(cities, size=n_customers, p=[0.36, 0.18, 0.13, 0.12, 0.11, 0.10]),
    })
    return stores, products, customers


def build_facts(rng: np.random.Generator, stores: pd.DataFrame, products: pd.DataFrame, customers: pd.DataFrame):
    start_ts = pd.Timestamp("2025-01-01")
    end_ts = pd.Timestamp("2026-11-30")
    total_days = (end_ts - start_ts).days

    order_offsets = rng.integers(0, total_days + 1, size=N_ORDERS)
    order_dates = pd.to_datetime([start_ts + timedelta(days=int(d)) for d in order_offsets])
    ship_lags = rng.integers(0, 6, size=N_ORDERS)
    ship_dates = order_dates + pd.to_timedelta(ship_lags, unit="D")

    store_ids = rng.choice(stores["store_id"].to_numpy(), size=N_ORDERS, p=[0.18, 0.12, 0.14, 0.11, 0.10, 0.09, 0.09, 0.09, 0.08])
    customer_ids = rng.choice(customers["customer_id"].to_numpy(), size=N_ORDERS)
    product_ids = rng.choice(products["product_id"].to_numpy(), size=N_ORDERS)

    price_map = products.set_index("product_id")["unit_price"].to_dict()
    cost_map = products.set_index("product_id")["unit_cost"].to_dict()

    quantities = rng.integers(1, 25, size=N_ORDERS)
    unit_prices = np.array([price_map[p] for p in product_ids], dtype=float)
    unit_costs = np.array([cost_map[p] for p in product_ids], dtype=float)

    gross_amount = np.round(quantities * unit_prices, 2)
    discount_rate = np.where(
        quantities >= 15,
        rng.uniform(0.05, 0.15, size=N_ORDERS),
        rng.choice([0.0, 0.02, 0.05, 0.08], size=N_ORDERS, p=[0.55, 0.20, 0.18, 0.07]),
    )
    discount_amount = np.round(gross_amount * discount_rate, 2)
    net_amount = np.round(gross_amount - discount_amount, 2)
    cogs = np.round(quantities * unit_costs, 2)
    profit = np.round(net_amount - cogs, 2)

    fact_sales = pd.DataFrame({
        "order_id": [f"ORD-{i:07d}" for i in range(1, N_ORDERS + 1)],
        "order_date": order_dates.date,
        "ship_date": ship_dates.date,
        "store_id": store_ids,
        "customer_id": customer_ids,
        "product_id": product_ids,
        "quantity": quantities,
        "gross_amount": gross_amount,
        "discount_amount": discount_amount,
        "net_amount": net_amount,
        "cogs": cogs,
        "profit": profit,
    })

    # ~6% returns on orders
    return_mask = rng.random(N_ORDERS) < 0.06
    ret_indices = np.flatnonzero(return_mask)
    reasons = rng.choice(
        ["Damaged in Transit", "Wrong SKU Delivered", "Expired Stock", "Customer Cancelled"],
        size=len(ret_indices),
        p=[0.35, 0.25, 0.20, 0.20],
    )
    ret_fraction = rng.choice([0.25, 0.5, 1.0], size=len(ret_indices), p=[0.15, 0.20, 0.65])
    ret_order_ids = fact_sales.iloc[ret_indices]["order_id"].to_numpy()
    ret_order_dates = pd.to_datetime(fact_sales.iloc[ret_indices]["order_date"])
    ret_lags = rng.integers(2, 22, size=len(ret_indices))
    ret_dates = (ret_order_dates + pd.to_timedelta(ret_lags, unit="D")).dt.date
    ret_amounts = np.round(fact_sales.iloc[ret_indices]["net_amount"].to_numpy() * ret_fraction, 2)

    fact_returns = pd.DataFrame({
        "return_id": [f"RET-{i:06d}" for i in range(1, len(ret_indices) + 1)],
        "order_id": ret_order_ids,
        "return_date": ret_dates,
        "return_amount": ret_amounts,
        "reason": reasons,
    })
    return fact_sales, fact_returns


def export_excel_audit(engine, out_path: str):
    monthly = pd.read_sql("SELECT * FROM retail_sales.vw_monthly_reconciliation", engine)
    perf = pd.read_sql(
        """
        SELECT
            product_name,
            category,
            COUNT(DISTINCT order_id) AS orders_count,
            SUM(gross_amount) AS gross_sales,
            SUM(discount_amount) AS discounts,
            SUM(net_amount) AS net_sales,
            SUM(return_amount) AS returns,
            SUM(realized_revenue) AS realized_revenue,
            SUM(gross_margin_after_returns) AS gross_margin
        FROM retail_sales.vw_sales_performance
        GROUP BY 1, 2
        ORDER BY realized_revenue DESC
        """,
        engine,
    )

    totals = monthly[[
        "orders_count", "total_gross", "total_discounts", "total_net_sales",
        "total_returns", "total_realized_revenue", "total_cogs", "total_gross_margin"
    ]].sum()

    summary = pd.DataFrame([
        ("Total Orders", int(totals["orders_count"])),
        ("Gross Sales (KSh)", round(float(totals["total_gross"]), 2)),
        ("Discounts (KSh)", round(float(totals["total_discounts"]), 2)),
        ("Net Sales (KSh)", round(float(totals["total_net_sales"]), 2)),
        ("Returns (KSh)", round(float(totals["total_returns"]), 2)),
        ("Realized Revenue (KSh)", round(float(totals["total_realized_revenue"]), 2)),
        ("COGS (KSh)", round(float(totals["total_cogs"]), 2)),
        ("Gross Margin After Returns (KSh)", round(float(totals["total_gross_margin"]), 2)),
    ], columns=["Metric", "Value"])

    audit = monthly[["month_start", "region", "channel", "total_gross", "total_discounts", "total_net_sales", "total_returns", "total_realized_revenue"]].copy()
    audit["net_check_diff"] = (audit["total_gross"] - audit["total_discounts"] - audit["total_net_sales"]).round(2)
    audit["realized_check_diff"] = (audit["total_net_sales"] - audit["total_returns"] - audit["total_realized_revenue"]).round(2)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Executive_Summary", index=False)
        monthly.to_excel(writer, sheet_name="Monthly_Reconciliation", index=False)
        audit.to_excel(writer, sheet_name="Variance_Audit", index=False)
        perf.to_excel(writer, sheet_name="Top_SKUs", index=False)


def main():
    rng = np.random.default_rng(SEED)
    fake = Faker()
    Faker.seed(SEED)

    stores, products, customers = build_dimensions(rng, fake)
    fact_sales, fact_returns = build_facts(rng, stores, products, customers)

    engine = create_engine(DB_URL)
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE TABLE retail_sales.fact_returns, retail_sales.fact_sales, "
            "retail_sales.dim_customers, retail_sales.dim_products, retail_sales.dim_stores CASCADE;"
        ))

    stores.to_sql("dim_stores", engine, schema="retail_sales", if_exists="append", index=False, method="multi", chunksize=1000)
    products.to_sql("dim_products", engine, schema="retail_sales", if_exists="append", index=False, method="multi", chunksize=1000)
    customers.to_sql("dim_customers", engine, schema="retail_sales", if_exists="append", index=False, method="multi", chunksize=1000)
    fact_sales.to_sql("fact_sales", engine, schema="retail_sales", if_exists="append", index=False, method="multi", chunksize=2000)
    fact_returns.to_sql("fact_returns", engine, schema="retail_sales", if_exists="append", index=False, method="multi", chunksize=2000)

    excel_out = os.path.join("excel", "sales_reconciliation_audit.xlsx")
    export_excel_audit(engine, excel_out)
    print(f"Loaded {len(fact_sales):,} sales rows, {len(fact_returns):,} return rows.")
    print(f"Exported audit workbook to {excel_out}")


if __name__ == "__main__":
    main()
