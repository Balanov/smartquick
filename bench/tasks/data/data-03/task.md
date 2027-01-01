Two files in the working directory describe orders: `orders.csv` with the columns `order_id,customer_id,product,units,unit_price_cents,status`, and `customers.csv` with the columns `customer_id,name,region,tier`.

Clean `orders.csv` in this order:
1. Strip leading and trailing whitespace from every field.
2. Drop rows where `units` is not a positive integer (digits only, above zero) or `unit_price_cents` is not a non-negative integer (digits only).
3. Drop rows whose `status` is `cancelled`.
4. Drop rows whose `customer_id` does not appear in `customers.csv`.
5. When an `order_id` still occurs more than once, keep only its first occurrence in file order.

Join each remaining row to its customer by `customer_id`, then compute:
- `orders`: the number of remaining rows;
- `revenue_cents_total`: the sum of units times unit_price_cents over those rows;
- `revenue_cents_by_region`: total revenue per customer region, one key for every region in `customers.csv`, 0 allowed;
- `orders_by_tier`: number of remaining rows per customer tier, one key for every tier in `customers.csv`;
- `top_region`: the region with the largest revenue, ties broken alphabetically.

Write `report.json` as one JSON object with exactly these five keys and integer values (maps of integers for the region and tier objects). Do not change the two CSV files. Only `report.json` is checked.
