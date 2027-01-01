"""Exit 0 if output-04 is solved: catalog.html presents the course catalog."""
import json
from html.parser import HTMLParser
from pathlib import Path

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def fail(message):
    print(message)
    raise SystemExit(1)


def clean(text):
    return " ".join(text.split())


class Element:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.parts = []

    def text(self):
        chunks = []
        for part in self.parts:
            chunks.append(part if isinstance(part, str) else part.text())
        return "".join(chunks)

    def elements(self):
        for part in self.parts:
            if isinstance(part, Element):
                yield part
                for nested in part.elements():
                    yield nested

    def find_all(self, tag=None, **wanted):
        for element in self.elements():
            if tag is not None and element.tag != tag:
                continue
            if all(element.attrs.get(key) == value for key, value in wanted.items()):
                yield element


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        element = Element(tag, dict(attrs), self.stack[-1])
        self.stack[-1].parts.append(element)
        if tag not in VOID:
            self.stack.append(element)

    def handle_startendtag(self, tag, attrs):
        element = Element(tag, dict(attrs), self.stack[-1])
        self.stack[-1].parts.append(element)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].parts.append(data)


def next_element(element):
    if element.parent is None:
        return None
    siblings = [part for part in element.parent.parts if isinstance(part, Element)]
    position = siblings.index(element)
    return siblings[position + 1] if position + 1 < len(siblings) else None


def check_prerequisites(element, course, where, full_text):
    codes = course["prerequisites"]
    links = list(element.find_all("a"))
    found = [clean(link.text()) for link in links]
    if found != codes:
        fail("%s lists prerequisites %r, expected %r" % (where, found, codes))
    hrefs = [link.attrs.get("href") for link in links]
    expected_hrefs = ["#course-%s" % code for code in codes]
    if hrefs != expected_hrefs:
        fail("%s prerequisite links are %r, expected %r" % (where, hrefs, expected_hrefs))
    if clean(element.text()) != full_text:
        fail("%s text is %r, expected %r" % (where, clean(element.text()), full_text))


if not Path("catalog.html").is_file():
    fail("catalog.html is missing")

with open("catalog.json", encoding="utf-8") as handle:
    catalog = json.load(handle)
departments = catalog["departments"]

text = Path("catalog.html").read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
line_count = len(text.splitlines())
if not 300 <= line_count <= 600:
    fail("catalog.html has %d lines, expected between 300 and 600" % line_count)

builder = TreeBuilder()
builder.feed(text)
builder.close()
root = builder.root

ids = {}
for element in root.elements():
    identifier = element.attrs.get("id")
    if identifier is None:
        continue
    if identifier in ids:
        fail("id %r is used more than once" % identifier)
    ids[identifier] = element

for required in ("html", "head", "body"):
    if not list(root.find_all(required)):
        fail("catalog.html must contain a <%s> element" % required)

if [clean(element.text()) for element in root.find_all("h1")] != ["Course Catalog"]:
    fail("catalog.html must have one <h1>Course Catalog</h1>")

sections = list(root.find_all("section"))
expected_sections = ["index"] + ["dept-%s" % dept["code"] for dept in departments]
if [section.attrs.get("id") for section in sections] != expected_sections:
    fail("sections are %r, expected %r" % ([section.attrs.get("id") for section in sections], expected_sections))

expected_headings = ["Index"] + [dept["name"] for dept in departments]
if [clean(element.text()) for element in root.find_all("h2")] != expected_headings:
    fail("the <h2> headings are %r, expected %r" % ([clean(e.text()) for e in root.find_all("h2")], expected_headings))

navs = list(root.find_all("nav", id="toc"))
if len(navs) != 1:
    fail('catalog.html must have exactly one <nav id="toc">')
items = list(navs[0].find_all("li"))
if not items:
    fail('<nav id="toc"> must hold a <ul> with one list item per section')
found_toc = [[(link.attrs.get("href"), clean(link.text())) for link in item.find_all("a")] for item in items]
expected_toc = [[("#index", "Index")]] + [[("#dept-%s" % dept["code"], dept["name"])] for dept in departments]
if found_toc != expected_toc:
    fail("the toc links are %r, expected %r" % (found_toc, expected_toc))

index_section = sections[0]
tables = list(index_section.find_all("table"))
if len(tables) != 1:
    fail("the index section must hold exactly one table")
rows = list(tables[0].find_all("tr"))
if not rows:
    fail("the index table has no rows")
header = [clean(cell.text()) for cell in rows[0].find_all("th")]
if header != ["Code", "Title", "Department", "Credits", "Prerequisites"]:
    fail("index table header is %r, expected ['Code', 'Title', 'Department', 'Credits', 'Prerequisites']" % header)

courses = [(dept, course) for dept in departments for course in dept["courses"]]
data_rows = rows[1:]
if len(data_rows) != len(courses):
    fail("the index table has %d course rows, expected %d" % (len(data_rows), len(courses)))
for row, (dept, course) in zip(data_rows, courses):
    cells = list(row.find_all("td"))
    if len(cells) != 5:
        fail("the index row of %s has %d cells, expected 5" % (course["code"], len(cells)))
    code_cell, title_cell, dept_cell, credits_cell, prereq_cell = cells
    links = list(code_cell.find_all("a"))
    if [clean(link.text()) for link in links] != [course["code"]]:
        fail("the Code cell of %s must hold one link with the course code" % course["code"])
    if links[0].attrs.get("href") != "#course-%s" % course["code"]:
        fail("the Code cell link of %s points to %r, expected %r" % (course["code"], links[0].attrs.get("href"), "#course-%s" % course["code"]))
    if clean(title_cell.text()) != course["title"]:
        fail("index row %s title is %r, expected %r" % (course["code"], clean(title_cell.text()), course["title"]))
    if clean(dept_cell.text()) != dept["name"]:
        fail("index row %s department is %r, expected %r" % (course["code"], clean(dept_cell.text()), dept["name"]))
    if clean(credits_cell.text()) != str(course["credits"]):
        fail("index row %s credits are %r, expected %r" % (course["code"], clean(credits_cell.text()), str(course["credits"])))
    check_prerequisites(prereq_cell, course, "the index row of %s" % course["code"], ", ".join(course["prerequisites"]) if course["prerequisites"] else "none")

for section, dept in zip(sections[1:], departments):
    found = [clean(element.text()) for element in section.find_all("h3")]
    expected = ["%s: %s" % (course["code"], course["title"]) for course in dept["courses"]]
    if found != expected:
        fail("the %s section holds course headings %r, expected %r" % (dept["code"], found, expected))

for dept, course in courses:
    heading = ids.get("course-%s" % course["code"])
    if heading is None or heading.tag != "h3":
        fail("course %s needs an <h3 id=\"course-%s\">" % (course["code"], course["code"]))
    if clean(heading.text()) != "%s: %s" % (course["code"], course["title"]):
        fail("course heading of %s is %r, expected %r" % (course["code"], clean(heading.text()), "%s: %s" % (course["code"], course["title"])))
    paragraph = next_element(heading)
    if paragraph is None or paragraph.tag != "p":
        fail("the heading of %s must be followed by a <p>" % course["code"])
    wanted = "Credits: %d. Prerequisites: %s" % (course["credits"], ", ".join(course["prerequisites"]) if course["prerequisites"] else "none")
    if clean(paragraph.text()) != wanted:
        fail("the paragraph of %s is %r, expected %r" % (course["code"], clean(paragraph.text()), wanted))
    check_prerequisites(paragraph, course, "the paragraph of %s" % course["code"], wanted)

for element in root.find_all("a"):
    href = element.attrs.get("href") or ""
    if href.startswith("#") and href[1:] not in ids:
        fail("link %r does not resolve to an id in the document" % href)

print("catalog.html matches catalog.json")
