`catalog.json` holds a course catalog: `term`, and `departments`, each with `code`, `name` and an ordered `courses` list (`code`, `title`, `credits`, `prerequisites` - a list of course codes).

Write `catalog.html`, a complete HTML document (with `<html>`, `<head>` and `<body>`) of 300 to 600 lines (one element per line):

1. `<h1>Course Catalog</h1>`.
2. `<nav id="toc">` holding a `<ul>` with one `<li><a href="#<id>">text</a></li>` per section below, in document order: the index (`#index`, text `Index`), then each department (`#dept-<code>`, text = its name).
3. `<section id="index">` with `<h2>Index</h2>` and a table whose header row has `<th>` cells `Code`, `Title`, `Department`, `Credits`, `Prerequisites`; one `<tr>` of `<td>` cells per course in catalog order, where the Code cell is a link to the course anchor (`<a href="#course-CS101">CS101</a>`) and the Prerequisites cell lists the prerequisite codes as links to their course anchors separated by `, `, or `none` when there are none.
4. After the index, one `<section id="dept-<code>">` per department in catalog order: `<h2><name></h2>`, then for each course `<h3 id="course-<code>"><code>: <title></h3>` followed by `<p>Credits: <n>. Prerequisites: <list></p>`, `<list>` being the same comma-separated links or `none`.

Do not change `catalog.json`.
