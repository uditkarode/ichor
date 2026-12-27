"""Who is on the terrace of tools/honore.py, and how they sit and stand."""

SIT = "sit_table_idle_neutral_01"


def someone(name, figure, at, heading, clip=SIT, seat=0.46, time=0.5):
    return {"name": name, "figure": figure, "at": at, "heading": heading, "clip": clip, "seat": seat, "time": time}


# Heading is clockwise from the street, so 90 faces the café.
PLACED = [
    someone("hood", "Female_Adult_01", (-0.28, -2.02), -28),
    someone("shirt", "Male_Adult_04", (-0.05, -2.78), -92),
    someone("cap", "Male_Adult_05", (0.62, -3.98), 100, "sit_table_gestic_thoughtful"),
    someone("black", "Female_Adult_02", (1.85, -3.36), -72),
    someone("green", "Female_Adult_07", (0.66, -5.35), 78, "sit_table_gestic_thoughtful"),
    someone("blond", "Female_Adult_08", (1.45, -5.62), -60, "sit_table_gestic_thoughtful"),
    someone("gray", "Male_Adult_09", (-0.03, -4.5), -88),
    someone("tank", "Female_Adult_15", (-1.36, -5.7), 85),
    someone("specs", "Male_Adult_12", (-1.40, -6.4), 92),
    someone("dark", "Male_Adult_14", (-0.04, -5.1), -95),
    someone("hat", "Male_Adult_16", (-0.05, -6.2), -90),
    someone("long", "Female_Adult_17", (0.05, -7.0), -80),
    someone("lady", "Business_Female_02", (0.42, -8.45), 88),
    someone("puffer", "Male_Adult_02", (0.95, -6.75), -80, "idle_neutral_01", 0.0),
    someone("curls", "Female_Adult_01", (-1.86, -9.0), 170, "walk_neutral_01", 0.0),
    someone("vest", "Male_Adult_05", (-1.55, -9.7), 172, "walk_neutral_01", 0.0, 0.3),
    someone("brown", "Male_Adult_04", (-1.52, -13.0), 175, "walk_neutral_02", 0.0),
    someone("orange", "Business_Male_07", (-1.10, -13.6), 178, "walk_neutral_01", 0.0, 0.8),
]


def make(folder):
    folder.mkdir(parents=True, exist_ok=True)
