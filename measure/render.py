"""Fill the measurement table in README.md and README.ru.md from measure/results.json.

    python measure/render.py

Only the block between the markers <!-- measure:start --> and <!-- measure:end -->
is replaced. A metric that is null in results.json is printed as "not measured".
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "measure" / "results.json").read_text(encoding="utf-8"))


def number(value, sep):
    return f"{value:,}".replace(",", sep)


def ratio(a, b):
    if a in (None, 0) or b is None:
        return "—"
    value = b / a
    return f"{value:.0f}×" if value >= 10 and abs(value - round(value)) < 0.05 else f"{value:.1f}×"


def ms(value):
    return "not measured" if value is None else f"{value:,.0f} ms".replace(",", " ")


def rows(lang):
    sq, fh = DATA["smartquick"], DATA["freehand"]
    sep = "," if lang == "en" else " "
    labels = {
        "en": ["Python files", "Lines of Python", "Runtime dependencies", "Unpacked bytes", "Static prefix, o200k_base tokens",
               "Start to first request, median of 10", "Harness overhead per turn, median of 5"],
        "ru": ["Python-файлов", "Строк Python", "Зависимостей во время выполнения", "Байт после распаковки", "Статический префикс, токены o200k_base",
               "От запуска до первого запроса, медиана из 10", "Накладные расходы харнесса на ход, медиана из 5"],
    }[lang]
    values = [
        (str(sq["py_files"]), str(fh["py_files"]), ratio(sq["py_files"], fh["py_files"])),
        (number(sq["lines_total"], sep), number(fh["lines_total"], sep), ratio(sq["lines_total"], fh["lines_total"])),
        (str(sq["runtime_dependencies"]), str(fh["runtime_dependencies"]), "—"),
        (number(sq["bytes"], sep), number(fh["unpacked_bytes"], sep), ratio(sq["bytes"], fh["unpacked_bytes"])),
        (str(sq["static_prefix_tokens"]), str(fh["static_prefix_tokens"]), ratio(sq["static_prefix_tokens"], fh["static_prefix_tokens"])),
        (ms(sq["startup_ms_median"]), ms(fh["startup_ms_median"]), ratio(sq["startup_ms_median"], fh["startup_ms_median"])),
        (ms(sq["per_turn_overhead_ms_median"]), ms(fh["per_turn_overhead_ms_median"]), ratio(sq["per_turn_overhead_ms_median"], fh["per_turn_overhead_ms_median"])),
    ]
    head = "| | SmartQuick | FreeHand " + fh["version"] + " | " + ("FreeHand is" if lang == "en" else "FreeHand") + " |"
    out = [head, "|---|---:|---:|---:|"]
    for label, (a, b, r) in zip(labels, values):
        out.append(f"| {label} | {a} | {b} | {r} |")
    return "\n".join(out)


def caption(lang):
    env = DATA["environment"]
    date = DATA["measured_at"][:10]
    version = DATA["freehand"]["version"]
    if lang == "en":
        return f"Measured {date} on {env['os'].split('-')[0]}, Python {env['python']}, against the freehand-ai {version} wheel from PyPI."
    return f"Измерено {date}: {env['os'].split('-')[0]}, Python {env['python']}, колесо freehand-ai {version} с PyPI."


for name, lang in (("README.md", "en"), ("README.ru.md", "ru")):
    path = ROOT / name
    text = path.read_text(encoding="utf-8")
    start, end = text.index("<!-- measure:start -->"), text.index("<!-- measure:end -->")
    block = "<!-- measure:start -->\n" + caption(lang) + "\n\n" + rows(lang) + "\n"
    path.write_text(text[:start] + block + text[end:], encoding="utf-8", newline="\n")
    print("updated", name)
