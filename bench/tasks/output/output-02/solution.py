"""Reference solution for output-02: build stations.html from stations.json."""
import json

with open("stations.json", encoding="utf-8") as handle:
    stations = json.load(handle)

ordered = sorted(stations, key=lambda station: station["temp_c"])
active = sum(1 for station in stations if station["status"] == "active")
offline = len(stations) - active
coldest = ordered[0]

lines = [
    "<!DOCTYPE html>",
    "<html>",
    "<head>",
    '<meta charset="utf-8">',
    "<title>Weather stations</title>",
    "</head>",
    "<body>",
    "<h1>Weather stations</h1>",
    "<table>",
    "<thead>",
    "<tr><th>ID</th><th>City</th><th>Country</th><th>Altitude (m)</th><th>Temperature (C)</th><th>Status</th></tr>",
    "</thead>",
    "<tbody>",
]
for station in ordered:
    lines.append(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%d</td><td>%.1f</td><td>%s</td></tr>"
        % (station["id"], station["city"], station["country"], station["altitude_m"], station["temp_c"], station["status"])
    )
lines += [
    "</tbody>",
    "</table>",
    '<p id="summary">Stations: %d. Active: %d. Offline: %d. Coldest: %s (%.1f C).</p>'
    % (len(stations), active, offline, coldest["city"], coldest["temp_c"]),
    "</body>",
    "</html>",
]

with open("stations.html", "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(lines) + "\n")
