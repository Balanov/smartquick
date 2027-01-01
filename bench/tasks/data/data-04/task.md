`products.csv` in the working directory has the columns `sku,name,category,unit_price_cents`. `shipments.json` holds a JSON list of objects with the keys `shipment_id`, `sku`, `quantity` and `destination`.

Clean the shipment entries in this order:
1. Strip leading and trailing whitespace from `sku` and `destination`, and lowercase `destination`.
2. Drop entries whose `sku` is not in `products.csv`.
3. Drop entries whose `quantity` is not a JSON integer greater than zero (strings, null and fractional numbers do not count).
4. When a `shipment_id` still occurs more than once, keep only its first entry in list order.

Join each remaining entry to its product by `sku`, then write two files:
- `summary.json`: one JSON object with exactly the keys `shipments` (number of remaining entries), `units` (sum of quantity), `revenue_cents_by_category` (sum of quantity times the product's unit_price_cents, one key for every category in `products.csv`, 0 allowed) and `top_destination` (the destination with the most shipped units, ties broken alphabetically). All counts are integers.
- `by_destination.csv`: the header line `destination,shipments,units`, then one line per destination of the remaining entries, sorted alphabetically by destination, with its entry count and unit total. Use commas with no spaces.

Do not change `products.csv` or `shipments.json`. Only `summary.json` and `by_destination.csv` are checked.
