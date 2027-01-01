Read `stations.json` in the working directory: a JSON array of objects with the keys `id`, `city`, `country`, `altitude_m`, `temp_c` and `status` (`active` or `offline`).

Write `stations.html`, a complete HTML document (with `<html>`, `<head>` and `<body>`) that contains:

1. A `<table>` whose header row has exactly these six `<th>` cells in this order: `ID`, `City`, `Country`, `Altitude (m)`, `Temperature (C)`, `Status`.
2. One `<tr>` of six `<td>` cells per station, sorted by temperature from coldest to warmest (all temperatures are different). The cells follow the header order; the temperature is written with one decimal place, e.g. `-12.3`, and the altitude is the plain integer.
3. A paragraph with `id="summary"` whose text is exactly
   `Stations: <total>. Active: <active>. Offline: <offline>. Coldest: <city> (<temp> C).`
   with the number of stations, the number of active and offline stations, and the city and temperature (one decimal) of the coldest station. For example: `Stations: 5. Active: 3. Offline: 2. Coldest: Oslo (-4.2 C).`

Do not change `stations.json`.
