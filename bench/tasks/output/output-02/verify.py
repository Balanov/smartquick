"""Exit 0 if output-02 is solved: stations.html lists every station and its summary."""
import json
from html.parser import HTMLParser
from pathlib import Path

HEADER = ["ID", "City", "Country", "Altitude (m)", "Temperature (C)", "Status"]


def fail(message):
    print(message)
    raise SystemExit(1)


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.tags = set()
        self.table_count = 0
        self.summary_tag = None
        self.summary_depth = 0
        self.summary_parts = []
        self.row = None
        self.cell = None
        self.cell_is_header = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.tags.add(tag)
        if tag == "table":
            self.table_count += 1
        if self.summary_tag is not None:
            if tag == self.summary_tag:
                self.summary_depth += 1
        elif attributes.get("id") == "summary":
            self.summary_tag = tag
            self.summary_depth = 1
        if tag == "tr":
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []
            self.cell_is_header = tag == "th"

    def handle_endtag(self, tag):
        if self.summary_tag == tag:
            self.summary_depth -= 1
            if self.summary_depth == 0:
                self.summary_tag = None
        if tag in ("th", "td") and self.cell is not None:
            if self.row is not None:
                self.row.append((self.cell_is_header, " ".join("".join(self.cell).split())))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.summary_tag is not None:
            self.summary_parts.append(data)


if not Path("stations.html").is_file():
    fail("stations.html is missing")

with open("stations.json", encoding="utf-8") as handle:
    stations = json.load(handle)

ordered = sorted(stations, key=lambda station: station["temp_c"])
expected_rows = [
    [item["id"], item["city"], item["country"], str(item["altitude_m"]), "%.1f" % item["temp_c"], item["status"]]
    for item in ordered
]

parser = PageParser()
parser.feed(Path("stations.html").read_text(encoding="utf-8"))
parser.close()

for required in ("html", "head", "body"):
    if required not in parser.tags:
        fail("stations.html must contain a <%s> element" % required)
if parser.table_count == 0:
    fail("stations.html has no <table>")
header_rows = [row for row in parser.rows if all(is_header for is_header, _ in row)]
if not header_rows:
    fail("the table has no header row of <th> cells")
header = [text for _, text in header_rows[0]]
if header != HEADER:
    fail("table header is %r, expected %r" % (header, HEADER))
data_rows = [[text for _, text in row] for row in parser.rows if not any(is_header for is_header, _ in row)]
if len(data_rows) != len(expected_rows):
    fail("table has %d data rows, expected %d" % (len(data_rows), len(expected_rows)))
for index, (got, want) in enumerate(zip(data_rows, expected_rows), start=1):
    if got != want:
        fail("row %d is %r, expected %r" % (index, got, want))

active = sum(1 for item in stations if item["status"] == "active")
offline = len(stations) - active
coldest = ordered[0]
want_summary = "Stations: %d. Active: %d. Offline: %d. Coldest: %s (%.1f C)." % (len(stations), active, offline, coldest["city"], coldest["temp_c"])
got_summary = " ".join("".join(parser.summary_parts).split())
if not got_summary:
    fail('stations.html has no element with id="summary" and text')
if got_summary != want_summary:
    fail("summary is %r, expected %r" % (got_summary, want_summary))

print("stations.html matches stations.json")
