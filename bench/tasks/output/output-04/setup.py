"""Create the initial state of task output-04: a course catalog."""
import json
import random

random.seed(4404)

DEPARTMENTS = [
    ("CS", "Computer Science", ["Algorithms", "Data Structures", "Compilers", "Networks"]),
    ("MA", "Mathematics", ["Calculus", "Linear Algebra", "Probability", "Topology"]),
    ("PH", "Physics", ["Mechanics", "Electromagnetism", "Optics", "Quantum Theory"]),
    ("BI", "Biology", ["Cell Biology", "Genetics", "Ecology", "Neurobiology"]),
    ("CH", "Chemistry", ["Organic Chemistry", "Physical Chemistry", "Analytical Chemistry", "Polymer Chemistry"]),
    ("HI", "History", ["Ancient Empires", "Medieval Europe", "Modern Asia", "Cold War"]),
    ("EN", "English", ["Poetry", "Drama", "The Novel", "Linguistics"]),
    ("EC", "Economics", ["Microeconomics", "Macroeconomics", "Econometrics", "Development Economics"]),
    ("AR", "Art History", ["Classical Sculpture", "Renaissance Painting", "Modern Architecture", "Photography"]),
    ("GE", "Geology", ["Mineralogy", "Volcanology", "Palaeontology", "Hydrology"]),
    ("MU", "Music", ["Harmony", "Counterpoint", "Orchestration", "Music History"]),
    ("PS", "Psychology", ["Perception", "Memory", "Social Psychology", "Psychopathology"]),
]

ROMAN = ["I", "II"]
flat_codes = []
departments = []
for dept_code, dept_name, topics in DEPARTMENTS:
    courses = []
    for slot in range(8):
        course_code = "%s%d" % (dept_code, 100 * (slot // 2 + 1) + slot % 2 + 1)
        title = "%s %s" % (topics[slot // 2], ROMAN[slot % 2])
        wanted = random.choices([0, 1, 2], weights=[35, 45, 20])[0]
        wanted = min(wanted, len(flat_codes))
        prerequisites = random.sample(flat_codes, wanted) if wanted else []
        courses.append({
            "code": course_code,
            "title": title,
            "credits": random.choice([2, 3, 4]),
            "prerequisites": prerequisites,
        })
        flat_codes.append(course_code)
    departments.append({"code": dept_code, "name": dept_name, "courses": courses})

catalog = {"term": "2027-Spring", "departments": departments}
with open("catalog.json", "w", encoding="utf-8", newline="\n") as handle:
    json.dump(catalog, handle, indent=2)
    handle.write("\n")
