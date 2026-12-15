import sqlite3
from copilot import tools


def _con():
    c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE areas(area_id TEXT, name TEXT, team_id TEXT, lat REAL, lon REAL)")
    c.executemany("INSERT INTO areas VALUES(?,?,?,?,?)", [
        ("NE-07", "Northeast Block 7", "T1", 0, 0),
        ("NW-07", "Northwest Block 7", "T2", 0, 0),
        ("SE-07", "Southeast Block 7", "T3", 0, 0),
        ("SW-07", "Southwest Block 7", "T4", 0, 0)])
    return c


def test_full_direction_names_resolve_to_their_own_area():
    c = _con()
    assert tools.area_id(c, "Northwest Block 7 wells") == "NW-07"
    assert tools.area_id(c, "northeast block 7") == "NE-07"
    assert tools.area_id(c, "southwest block 7") == "SW-07"
    assert tools.area_id(c, "southeast block 7") == "SE-07"


def test_abbreviated_direction_still_resolves():
    c = _con()
    assert tools.area_id(c, "NW-7") == "NW-07"
    assert tools.area_id(c, "se 7") == "SE-07"
