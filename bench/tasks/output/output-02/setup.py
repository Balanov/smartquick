"""Create the initial state of task output-02: a list of weather stations."""
import json
import random

random.seed(2202)

COUNTRIES = ["Norway", "Finland", "Estonia", "Poland", "Austria", "Spain", "Portugal", "Greece", "Ireland", "Iceland", "Canada", "Chile", "Japan", "Kenya", "Peru", "Nepal"]
PREFIXES = ["Nord", "Sud", "Ost", "West", "Val", "Berg", "Holm", "Fjord", "Salis", "Kamen", "Linden", "Ravn"]
SUFFIXES = ["stad", "dal", "vik", "holm", "berg", "moor", "feld", "haven", "ridge", "bay"]

temperatures = random.sample(range(-180, 430), 120)
stations = []
for number in range(1, 121):
    prefix = PREFIXES[(number - 1) % len(PREFIXES)]
    suffix = SUFFIXES[((number - 1) // len(PREFIXES)) % len(SUFFIXES)]
    stations.append({
        "id": "ST-%03d" % number,
        "city": prefix + suffix,
        "country": random.choice(COUNTRIES),
        "altitude_m": random.randint(0, 3200),
        "temp_c": temperatures[number - 1] / 10,
        "status": "active" if random.random() < 0.8 else "offline",
    })

with open("stations.json", "w", encoding="utf-8", newline="\n") as handle:
    json.dump(stations, handle, indent=2)
    handle.write("\n")
