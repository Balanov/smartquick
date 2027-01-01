"""Reference solution for output-04: build catalog.html from catalog.json."""
import json

with open("catalog.json", encoding="utf-8") as handle:
    catalog = json.load(handle)

departments = catalog["departments"]


def course_link(code):
    return '<a href="#course-%s">%s</a>' % (code, code)


def prereq_links(codes):
    if not codes:
        return "none"
    return ", ".join(course_link(code) for code in codes)


lines = [
    "<!DOCTYPE html>",
    "<html>",
    "<head>",
    '<meta charset="utf-8">',
    "<title>Course Catalog</title>",
    "</head>",
    "<body>",
    "<h1>Course Catalog</h1>",
    '<nav id="toc">',
    "<ul>",
    '<li><a href="#index">Index</a></li>',
]
for dept in departments:
    lines.append('<li><a href="#dept-%s">%s</a></li>' % (dept["code"], dept["name"]))
lines += [
    "</ul>",
    "</nav>",
    '<section id="index">',
    "<h2>Index</h2>",
    "<table>",
    "<thead>",
    "<tr><th>Code</th><th>Title</th><th>Department</th><th>Credits</th><th>Prerequisites</th></tr>",
    "</thead>",
    "<tbody>",
]
for dept in departments:
    for course in dept["courses"]:
        lines.append(
            "<tr><td>%s</td><td>%s</td><td>%s</td><td>%d</td><td>%s</td></tr>"
            % (course_link(course["code"]), course["title"], dept["name"], course["credits"], prereq_links(course["prerequisites"]))
        )
lines += ["</tbody>", "</table>", "</section>"]
for dept in departments:
    lines += ["", '<section id="dept-%s">' % dept["code"], "<h2>%s</h2>" % dept["name"]]
    for course in dept["courses"]:
        lines.append('<h3 id="course-%s">%s: %s</h3>' % (course["code"], course["code"], course["title"]))
        lines.append("<p>Credits: %d. Prerequisites: %s</p>" % (course["credits"], prereq_links(course["prerequisites"])))
    lines.append("</section>")
lines += ["</body>", "</html>"]

with open("catalog.html", "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(lines) + "\n")
