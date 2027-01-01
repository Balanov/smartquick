The file `sales.csv` in the working directory has the columns `date,region,channel,units,unit_price_cents`. The revenue of a row is `units` multiplied by `unit_price_cents`.

For every region that appears in the file, compute the total revenue of its rows. Write the result to `revenue_by_region.json` as one JSON object that maps each region name to its total revenue in cents as an integer, for example `{"north": 123456}`. Use exactly the region names from the file, one key per region, and no other keys.

Do not change `sales.csv`. Only `revenue_by_region.json` is checked.
