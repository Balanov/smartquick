`regions.csv` has `region`, `manager`; `sales.csv` has `order_id`, `date`, `region`, `product`, `units`, `unit_price` (one row per order, 2026). Write `regional-report.md`, a Markdown report of 300-600 lines.

Start with the title `# Regional Sales Report`, then `##` sections in this order: `Contents`, `Overview`, one `Region: <name>` per region sorted alphabetically, `Summary`. Anchors: `contents`, `overview`, `summary`, `region-<name in lowercase>`.

- `## Contents`: one line `- [<heading>](#<anchor>)` per other `##` section, in order.
- `## Overview`: a table `| Region | Orders | Units | Revenue |`, one row per region, revenue highest first (ties by name); the region cell links to its section, e.g. `[North](#region-north)`. The last row starts with `All regions` and holds the totals.
- `## Region: <name>`: the line `Manager: <manager>. Orders: <n>. Units: <n>. Revenue: <x.xx>.`; a table `| Product | Orders | Units | Revenue |`, one row per product sold there, highest revenue first (ties by name); a table `| Month | Orders | Revenue |`, months `01` to `06` in order; the last line `Back to [Contents](#contents).`
- `## Summary`: bullets `- Total revenue: <x.xx>`, `- Total orders: <n>`, `- Total units: <n>`, `- Top region: [<name>](#<anchor>) with <x.xx>.` for the highest-revenue region, `- Average order value: <x.xx>.` (total revenue / total orders, rounded to 2 decimals).

Amounts: two decimals, no thousands separators; counts: integers. Do not change the input files.
