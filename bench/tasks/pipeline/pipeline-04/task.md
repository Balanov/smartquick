`run.py` merges the shipment files in `data/` and totals the weight per destination, but the result is wrong. Fix `run.py` so that running `python run.py` in the working directory writes the correct `out/totals.txt`. Edit only `run.py`; do not change the files in `data/`.

The files `data/shipments-1.csv`, `data/shipments-2.csv` and `data/shipments-3.csv` are separated by semicolons (`;`) and have the header `shipment_id;destination;weight_kg`. Weights use a decimal comma: `12,5` means 12.5 kg.

Rules:

- Read the parts in the order 1, 2, 3. A shipment id may appear again in a later part; the later record then replaces the earlier one completely, including its destination and its weight.
- Every remaining shipment counts once, under its final destination.
- `out/totals.txt` has one line per destination, ordered by total weight from heaviest to lightest, ties broken by destination name. Each line has exactly this form: `Leipzig: 4 shipments, 31.5 kg` — the destination, a colon, the number of shipments, the word `shipments`, the total weight with exactly one decimal, and `kg`.