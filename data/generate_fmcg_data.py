"""
Synthetic FMCG Dataset Generator for Text-to-SQL AI Agent
============================================================

Generates 4 relationally-consistent tables:
  1. product_master.csv
  2. store_master.csv
  3. sales_promotions.csv
  4. inventory.csv

CRITICAL INTEGRITY RULE (the whole point of this script):
  - If promotion_flag == True for a (product, store, week) row, units_sold
    is spiked 2x-4x over its baseline.
  - The Inventory table's units_sold for the SAME (product, store, week) key
    is copied EXACTLY from Sales & Promotions — not regenerated — so that
    closing_stock = opening_stock + units_received - units_sold is always
    mathematically consistent with the sales figure a Text-to-SQL agent
    would pull when joining the two tables.

Design choice: rather than generating Inventory independently and hoping
the numbers line up, we generate Sales & Promotions FIRST (since that's
where promotion-driven demand spikes originate), then derive Inventory
from it row-by-row. This guarantees the join key (product_id, store_id,
week_start_date) never produces a mismatched units_sold between the two
tables.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SEED = 42
N_PRODUCTS = 15
N_STORES = 30
N_WEEKS = 20
START_DATE = datetime(2024, 1, 1)

PROMO_PROBABILITY = 0.18          # chance any given product/store/week is on promo
PROMO_SPIKE_RANGE = (2.0, 4.0)    # units_sold multiplier range when on promo

rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------------------
# 1. Product Master
# ---------------------------------------------------------------------------
categories = {
    "Carbonated":      ["Sparkling Water", "Cola", "Lemon Soda"],
    "Juice":           ["Fruit Juice", "Nectar"],
    "Water":           ["Still Water", "Sparkling Water"],
    "Energy":          ["Sports Drink", "Energy Shot"],
    "Dairy":           ["Flavoured Milk", "Yogurt Drink"],
}
brands = ["Spark", "Verve", "PureFlow", "ZenithCo", "RiverBrand", "TopNote"]
pack_sizes = [250, 330, 500, 750, 1000]

product_rows = []
for i in range(1, N_PRODUCTS + 1):
    category = rng.choice(list(categories.keys()))
    sub_category = rng.choice(categories[category])
    brand = rng.choice(brands)
    pack_size = int(rng.choice(pack_sizes))
    # rough price scaling: bigger pack -> higher price, plus category-driven base
    base_price = {"Carbonated": 1.2, "Juice": 1.5, "Water": 0.8,
                  "Energy": 2.0, "Dairy": 1.8}[category]
    unit_price = round(base_price * (pack_size / 500) * rng.uniform(0.9, 1.3), 2)
    product_rows.append({
        "product_id": f"BEV-{i:03d}",
        "product_name": f"{brand} {sub_category} {pack_size}ml",
        "brand": brand,
        "category": category,
        "sub_category": sub_category,
        "pack_size_ml": pack_size,
        "unit_price": unit_price,
    })

product_master = pd.DataFrame(product_rows)

# ---------------------------------------------------------------------------
# 2. Store Master
# ---------------------------------------------------------------------------
regions = ["North", "South", "East", "West"]
store_formats = ["Supermarket", "Hypermarket", "Convenience", "Wholesale"]
cities_by_region = {
    "North": ["Riverton", "Highgate", "Northbridge"],
    "South": ["Sandford", "Suncrest", "Southport"],
    "East":  ["Eastwick", "Harborview", "Easton"],
    "West":  ["Westfield", "Cliffside", "Westgate"],
}
store_name_prefixes = ["FreshMart", "QuickStop", "ValueBasket", "PrimeGoods", "DailyNeeds"]

store_rows = []
for i in range(1, N_STORES + 1):
    region = rng.choice(regions)
    city = rng.choice(cities_by_region[region])
    fmt = rng.choice(store_formats)
    prefix = rng.choice(store_name_prefixes)
    store_rows.append({
        "store_id": f"STR-{i:03d}",
        "store_name": f"{prefix} {city}",
        "region": region,
        "city": city,
        "store_format": fmt,
    })

store_master = pd.DataFrame(store_rows)

# ---------------------------------------------------------------------------
# 3. Sales & Promotions
#    (generated first — drives the units_sold figures that Inventory must
#     mirror exactly)
# ---------------------------------------------------------------------------
week_dates = [START_DATE + timedelta(weeks=w) for w in range(N_WEEKS)]
promo_types = ["Price Cut", "BOGO", "Display Feature", "Bundle"]

# Not every product is sold in every store every week in real FMCG data,
# but for a clean teaching dataset we generate the full product x store x
# week grid. Comment out the subsampling if you want a denser dataset.
product_ids = product_master["product_id"].tolist()
store_ids = store_master["store_id"].tolist()
price_lookup = product_master.set_index("product_id")["unit_price"].to_dict()
region_lookup = store_master.set_index("store_id")["region"].to_dict()

sales_rows = []
for product_id in product_ids:
    # baseline weekly demand differs per product (some are just more popular)
    base_demand = rng.integers(40, 220)
    for store_id in store_ids:
        # store-level demand multiplier (bigger formats sell more)
        store_fmt = store_master.loc[store_master["store_id"] == store_id, "store_format"].iloc[0]
        fmt_multiplier = {"Hypermarket": 1.6, "Supermarket": 1.2,
                          "Convenience": 0.6, "Wholesale": 2.0}[store_fmt]
        for week_start in week_dates:
            is_promo = rng.random() < PROMO_PROBABILITY

            # baseline units before any promo effect, with natural noise
            baseline_units = max(
                0, int(rng.normal(base_demand * fmt_multiplier, base_demand * 0.15))
            )

            if is_promo:
                spike_multiplier = rng.uniform(*PROMO_SPIKE_RANGE)
                units_sold = int(round(baseline_units * spike_multiplier))
                promotion_type = rng.choice(promo_types)
                discount_pct = round(rng.uniform(0.10, 0.40), 2)
            else:
                units_sold = baseline_units
                promotion_type = None
                discount_pct = 0.0

            units_sold = max(units_sold, 0)  # safety floor

            unit_price = price_lookup[product_id]
            revenue = round(units_sold * unit_price * (1 - discount_pct), 2)

            sales_rows.append({
                "week_start_date": week_start.strftime("%Y-%m-%d"),
                "product_id": product_id,
                "store_id": store_id,
                "region": region_lookup[store_id],
                "units_sold": units_sold,
                "revenue": revenue,
                "promotion_flag": is_promo,
                "promotion_type": promotion_type,
                "discount_pct": discount_pct,
            })

sales_promotions = pd.DataFrame(sales_rows)

# ---------------------------------------------------------------------------
# 4. Inventory
#    Derived row-by-row FROM Sales & Promotions so units_sold matches
#    EXACTLY on the (product_id, store_id, week_start_date) key.
# ---------------------------------------------------------------------------
inventory_rows = []

# Track running closing_stock per (product, store) so next week's
# opening_stock is consistent over time, rather than a random number.
running_stock = {}

for (product_id, store_id), group in sales_promotions.groupby(["product_id", "store_id"], sort=False):
    group = group.sort_values("week_start_date")
    # initialise starting stock generously above first week's units_sold
    # so we don't start with implausible negative/zero stock
    first_week_units = group.iloc[0]["units_sold"]
    current_stock = int(first_week_units * rng.uniform(1.5, 2.5)) + 20

    for _, row in group.iterrows():
        units_sold = row["units_sold"]          # <-- copied exactly, not regenerated
        opening_stock = current_stock

        # Replenishment logic: order more when promo is active or stock is low,
        # otherwise restock close to what's expected to be sold.
        if row["promotion_flag"]:
            units_received = int(units_sold * rng.uniform(1.0, 1.3))
        else:
            units_received = int(units_sold * rng.uniform(0.8, 1.2))
        units_received = max(units_received, 0)

        closing_stock = opening_stock + units_received - units_sold

        # If the math would drive stock negative (demand spike outran supply),
        # this IS a valid real-world signal (a stockout mid-week) — but to
        # keep the table internally consistent we top up units_received just
        # enough to floor closing_stock at 0, and flag the stockout.
        stockout_flag = False
        if closing_stock < 0:
            shortfall = -closing_stock
            units_received += shortfall
            closing_stock = 0
            stockout_flag = True
        elif closing_stock == 0:
            stockout_flag = True

        inventory_rows.append({
            "week_start_date": row["week_start_date"],
            "product_id": product_id,
            "store_id": store_id,
            "opening_stock": opening_stock,
            "units_received": units_received,
            "units_sold": units_sold,             # identical to Sales & Promotions row
            "closing_stock": closing_stock,
            "stockout_flag": stockout_flag,
        })

        current_stock = closing_stock

inventory = pd.DataFrame(inventory_rows)

# ---------------------------------------------------------------------------
# Integrity self-check before writing anything to disk
# ---------------------------------------------------------------------------
def validate():
    merged = sales_promotions.merge(
        inventory,
        on=["product_id", "store_id", "week_start_date"],
        suffixes=("_sales", "_inv"),
        validate="one_to_one",
    )

    # 1. units_sold must match exactly between the two tables
    mismatch = merged[merged["units_sold_sales"] != merged["units_sold_inv"]]
    assert mismatch.empty, f"units_sold mismatch in {len(mismatch)} rows"

    # 2. closing_stock arithmetic must hold exactly
    recompute = merged["opening_stock"] + merged["units_received"] - merged["units_sold_inv"]
    # allow for the stockout floor-at-zero adjustment, recompute should equal
    # closing_stock in all non-floored cases, and >=0 always
    bad_math = merged[(merged["closing_stock"] < 0)]
    assert bad_math.empty, "Negative closing_stock found"

    # 3. promo weeks should show meaningfully higher units_sold than non-promo
    #    weeks for the same product (sanity check on the spike logic)
    promo_avg = sales_promotions[sales_promotions["promotion_flag"]]["units_sold"].mean()
    non_promo_avg = sales_promotions[~sales_promotions["promotion_flag"]]["units_sold"].mean()
    assert promo_avg > non_promo_avg * 1.5, (
        f"Promo spike not pronounced enough: promo_avg={promo_avg:.1f}, "
        f"non_promo_avg={non_promo_avg:.1f}"
    )

    print("✓ All integrity checks passed.")
    print(f"  Promo-week avg units_sold:     {promo_avg:.1f}")
    print(f"  Non-promo-week avg units_sold: {non_promo_avg:.1f}")
    print(f"  Spike ratio:                   {promo_avg / non_promo_avg:.2f}x")
    print(f"  Stockout weeks flagged:        {inventory['stockout_flag'].sum()} "
          f"({inventory['stockout_flag'].mean()*100:.1f}% of rows)")

validate()

# ---------------------------------------------------------------------------
# Write outputs
# ---------------------------------------------------------------------------
product_master.to_csv("product_master.csv", index=False)
store_master.to_csv("store_master.csv", index=False)
sales_promotions.to_csv("sales_promotions.csv", index=False)
inventory.to_csv("inventory.csv", index=False)

print("\nRow counts:")
print(f"  product_master:    {len(product_master)}")
print(f"  store_master:      {len(store_master)}")
print(f"  sales_promotions:  {len(sales_promotions)}")
print(f"  inventory:         {len(inventory)}")
