"""Savegame-Logik für das Tavern Master Savegame Tool.

Alle Operationen arbeiten direkt auf der zuvor frisch von der Festplatte
geladenen JSON-Struktur. Es gibt weder Cache noch Index noch Datenbank:
Jede Bearbeitung lädt die Datei neu, ändert sie und schreibt sie sofort
zurück.

Die verwendeten Spielwerte (Höchstlevel, Fähigkeiten je Mitarbeitertyp,
Speisen-Maximum usw.) entsprechen der Spiellogik von Tavern Master
(Assembly-CSharp: StaffModel, StaffUtil, FoodsModel).
"""

import codecs
import json
import os
import random
import time
from pathlib import Path

VERSION = "1.2.0"

# --------------------------------------------------------------------------
# Feste Vorgaben des Tools
# --------------------------------------------------------------------------
MONEY_CHEAT = 9_999_999
BARREL_VOLUME = 99_999
CRATE_VOLUME = 99_999
CRATE_DRAIN_AMOUNT = 1_000
DRAIN_OPTIONS = (1_000, 2_000)
SALARY_MIN = 0
SALARY_MAX = 1_000_000

# --------------------------------------------------------------------------
# Spielwerte (aus der Spiellogik übernommen)
# --------------------------------------------------------------------------
# Level wird im Spielstand 0-basiert gespeichert: 9 entspricht Stufe 10.
MAX_STAFF_LEVEL = 9
MIN_STAFF_LEVEL = 0
LEVEL_UP_SALARY = 7          # StaffModel.LevelUpEmployee: Gehalt +7
LEVEL_UP_MOOD = 35           # StaffModel.LevelUpEmployee: Stimmung +35
MAX_MOOD = 100               # StaffModel.RecalculateMood begrenzt auf 100
MIN_FOOD_LEVEL = 1
MAX_FOOD_LEVEL = 5           # FoodsModel.MaxFoodLevel (5 Sterne)

TRAIT_DOUBLE_XP = 12
STAT_DRINKS = 1              # TavernData.StatType.NumberOfDrinksToCarry
CARRY_TRAIT_MAX = 8          # Fähigkeit "Trägt 8 Getränke"

STAFF_TYPES = {
    0: "Barkeeper",
    1: "Kellnerin",
    2: "Koch",
    3: "Wache",
    4: "Forscher",
    5: "Brauereiarbeiter",
}

# StaffModel.WaitressTraits / BartenderTraits / ChefTraits / ScientistTraits /
# BreweryWorkerTraits
TRAITS_BY_TYPE = {
    1: (1, 2, 3, 5, 7, 12, 15),
    0: (6, 7, 12, 15),
    2: (4, 7, 12, 15, 10, 8, 9),
    4: (7, 12, 15),
    5: (7, 12, 15, 4),
}

TRAIT_NAMES = {
    1: "+1 Trinkgeld je Getränk",
    2: "+5 Trinkgeld je Speise",
    3: "Putzen senkt Stimmung nicht",
    4: "Kein Tempoverlust beim Tragen",
    5: "Trägt 8 Getränke",
    6: "Trägt 8 Getränke",
    7: "Stimmung sinkt 20 % langsamer",
    8: "+2 Münzen je Dessert",
    9: "+2 Münzen je Hauptgericht",
    10: "+2 Münzen je Suppe",
    11: "Doppelte Suppenzubereitung (alt)",
    12: "Doppelte Erfahrung",
    13: "Loyal",
    14: "Keine freien Tage",
    15: "Berühmt (mehr Gäste)",
}

# Fähigkeit, die das Getränke-Tragelimit (Stat 1) auf 8 erhöht, und das
# Grundlimit ohne diese Fähigkeit (StaffUtil.GenerateNewWaitress/-Bartender).
CARRY_TRAIT_BY_TYPE = {1: 5, 0: 6}
CARRY_BASE_MAX_BY_TYPE = {1: 5, 0: 6}

DRINK_NAMES = {
    1: "Bier", 2: "Wein", 3: "Cider", 4: "Met", 5: "Limonade", 6: "Wasser",
    7: "Ale", 8: "Milch", 9: "Schwarztee", 10: "Früchtetee", 11: "Glühwein",
    12: "Kaffee", 13: "Warme Milch", 14: "Rum", 15: "Orangensaft", 16: "Grog",
    17: "Gin", 18: "Weißwein", 19: "Erdnüsse",
}

INGREDIENT_NAMES = {
    1: "Fleisch", 2: "Obst", 3: "Gemüse", 4: "Weizen", 5: "Käse",
    6: "Kokosnuss", 7: "Walnuss", 8: "Erdbeeren", 9: "Schinken",
    10: "Truthahn", 11: "Grüne Erbsen", 12: "Pilze", 13: "Forelle",
}

FOOD_NAMES = {
    1: "Gebratener Fisch", 2: "Fisch (Variante)", 3: "Hähnchenkeulen",
    4: "Steak", 5: "Obstschale", 6: "Kuchen", 7: "Tomatensuppe",
    8: "Gemüsesuppe", 9: "Lauchsuppe", 10: "Brot", 11: "Brötchen",
    12: "Pastete", 13: "Kokospudding", 14: "Grüne Erbsen",
    15: "Erdbeerkuchen", 16: "Walnusskuchen", 17: "Truthahn",
    18: "Pilzsuppe", 19: "Schinken", 20: "Käse", 21: "Fischeintopf",
    22: "Piraten-Tomatensuppe", 23: "Piraten-Maissuppe", 24: "Piraten-Ramen",
    25: "Piraten-Kürbissuppe", 26: "Piraten-Pilzsuppe",
    27: "Piraten-Garnelenreis", 28: "Piraten-Steak",
    29: "Piraten-Hähnchenschenkel", 30: "Piraten-Hähnchen (ganz)",
    31: "Piraten-Fisch", 32: "Piraten-Pastete", 33: "Piraten-Reisschüssel",
    34: "Piraten-Haferbrei", 35: "Piraten-Rosinenkekse",
    36: "Piraten-Zimtschnecke",
}

SAVE_FOLDER_PARTS = ("AppData", "LocalLow", "Untitled Studio", "Tavern Master", "CustomSave")
HEADER_PROBE_BYTES = 4096
HEADER_KEY = '"LatestSaveFileVersion"'
TEMP_SUFFIX = ".tmst-tmp"


class SaveGameError(Exception):
    """Fehler beim Lesen, Prüfen oder Schreiben eines Spielstands."""


def staff_type_name(type_id):
    return STAFF_TYPES.get(type_id, "Typ {}".format(type_id))


def trait_name(trait_id):
    return TRAIT_NAMES.get(trait_id, "Fähigkeit #{}".format(trait_id))


def drink_name(drink_id):
    return DRINK_NAMES.get(drink_id, "Getränk #{}".format(drink_id))


def ingredient_name(ingredient_id):
    return INGREDIENT_NAMES.get(ingredient_id, "Ware #{}".format(ingredient_id))


def food_name(food_id):
    return FOOD_NAMES.get(food_id, "Speise #{}".format(food_id))


def fmt_int(value):
    """Ganzzahl mit deutschem Tausenderpunkt."""
    try:
        return "{:,}".format(int(value)).replace(",", ".")
    except (TypeError, ValueError):
        return str(value)


# --------------------------------------------------------------------------
# Savegame-Verzeichnis und Erkennung
# --------------------------------------------------------------------------
def default_save_folder():
    base = os.environ.get("USERPROFILE") or str(Path.home())
    return Path(base).joinpath(*SAVE_FOLDER_PARTS)


def is_savegame(path):
    """Schnelle Erkennung anhand des Dateikopfs (ohne vollständiges Parsen)."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(HEADER_PROBE_BYTES)
    except OSError:
        return False
    if head.startswith(codecs.BOM_UTF8):
        head = head[len(codecs.BOM_UTF8):]
    text = head.decode("utf-8", errors="ignore").lstrip()
    return text.startswith("{") and HEADER_KEY in text


def find_savegames(folder):
    """Alle Tavern-Master-Spielstände (*.json) im Verzeichnis, nach Name sortiert."""
    folder = Path(folder)
    found = []
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return found
    for entry in entries:
        if entry.is_file() and entry.name.lower().endswith(".json") and is_savegame(entry.path):
            found.append(Path(entry.path))
    found.sort(key=lambda p: p.name.lower())
    return found


def json_file_signature(folder):
    """Namen aller *.json-Dateien – zum Erkennen neuer oder gelöschter Spielstände."""
    try:
        return tuple(sorted(
            entry.name for entry in os.scandir(folder)
            if entry.is_file() and entry.name.lower().endswith(".json")
        ))
    except OSError:
        return ()


def resolve_save_folder(tool_dir):
    """Verzeichnis des Tools (CustomSave); ersatzweise der Standardpfad des Spiels."""
    tool_dir = Path(tool_dir)
    if find_savegames(tool_dir):
        return tool_dir
    fallback = default_save_folder()
    if fallback.is_dir() and fallback.resolve() != tool_dir.resolve():
        return fallback
    return tool_dir


# --------------------------------------------------------------------------
# Laden und Speichern
# --------------------------------------------------------------------------
class SaveDocument:
    """Frisch geladener Spielstand inklusive Dateiformat-Details."""

    def __init__(self, path, data, bom, tail):
        self.path = Path(path)
        self.data = data
        self.bom = bom
        self.tail = tail


def load_document(path):
    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise SaveGameError("Die Datei „{}“ wurde nicht gefunden.".format(path.name))
    except OSError as exc:
        raise SaveGameError("Die Datei „{}“ kann nicht gelesen werden: {}".format(path.name, exc))
    bom = raw.startswith(codecs.BOM_UTF8)
    body = raw[len(codecs.BOM_UTF8):] if bom else raw
    stripped = body.rstrip()
    tail = body[len(stripped):]
    try:
        data = json.loads(stripped.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise SaveGameError("„{}“ ist keine gültige Spielstanddatei: {}".format(path.name, exc))
    if not isinstance(data, dict) or not isinstance(data.get("TavernModelBase"), dict):
        raise SaveGameError("„{}“ enthält keinen Tavern-Master-Spielstand.".format(path.name))
    return SaveDocument(path, data, bom, tail)


def save_document(doc):
    """Schreibt atomar (Temp-Datei + Ersetzen) und prüft das Ergebnis."""
    text = json.dumps(doc.data, ensure_ascii=False, separators=(",", ":"))
    payload = (codecs.BOM_UTF8 if doc.bom else b"") + text.encode("utf-8") + doc.tail
    tmp_path = doc.path.with_name(doc.path.name + TEMP_SUFFIX)
    try:
        with open(tmp_path, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        last_error = None
        for _attempt in range(5):
            try:
                os.replace(tmp_path, doc.path)
                last_error = None
                break
            except PermissionError as exc:
                last_error = exc
                time.sleep(0.3)
        if last_error is not None:
            raise last_error
    except OSError as exc:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise SaveGameError(
            "Speichern von „{}“ fehlgeschlagen: {}\n"
            "Ist die Datei gerade vom Spiel geöffnet?".format(doc.path.name, exc))
    try:
        written = doc.path.read_bytes()
    except OSError as exc:
        raise SaveGameError("Kontrolle nach dem Speichern fehlgeschlagen: {}".format(exc))
    if written != payload:
        raise SaveGameError("Kontrolle nach dem Speichern fehlgeschlagen: Dateiinhalt weicht ab.")


def file_state(path):
    """(Änderungszeit, Größe) – erkennt externe Änderungen durch das Spiel."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def apply_operation(path, operation, *args):
    """Lädt den Spielstand neu, führt die Operation aus und speichert sofort.

    Rückgabe: (Meldung, frisch geschriebenes SaveDocument)
    """
    doc = load_document(path)
    message = operation(doc.data, *args)
    save_document(doc)
    return message, doc


# --------------------------------------------------------------------------
# Zugriff auf Bereiche des Spielstands
# --------------------------------------------------------------------------
def _section(data, key):
    section = data.get(key)
    return section if isinstance(section, dict) else {}


def _list(container, key):
    value = container.get(key)
    return value if isinstance(value, list) else []


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _staff(data):
    return [s for s in _list(_section(data, "StaffModelBase"), "StaffInfos") if isinstance(s, dict)]


def _guards(data):
    return [s for s in _list(_section(data, "StaffModelBase"), "GuardInfos") if isinstance(s, dict)]


def _barrels(data):
    result = []
    for bar in _list(_section(data, "DrinksModelBase"), "BarInfos"):
        if isinstance(bar, dict):
            for info in _list(bar, "DrinkInfos"):
                if isinstance(info, dict):
                    result.append((bar, info))
    return result


def _crate_items(data):
    result = []
    for crate in _list(_section(data, "FoodsModelBase"), "CrateInfos"):
        if isinstance(crate, dict):
            for item in _list(crate, "Ingredients"):
                if isinstance(item, dict):
                    result.append((crate, item))
    return result


def _traits(staff):
    traits = staff.get("Traits")
    if not isinstance(traits, list):
        traits = []
        staff["Traits"] = traits
    return traits


def _drinks_stat(staff):
    for stat in _list(staff, "Stats"):
        if isinstance(stat, dict) and _int(stat.get("Type")) == STAT_DRINKS:
            return stat
    return None


def _sync_carry_stat(staff):
    """Gleicht das Getränke-Tragelimit an die Fähigkeit „Trägt 8 Getränke“ an.

    Spiellogik: Fähigkeit 5 (Kellnerin) bzw. 6 (Barkeeper) setzt MaxPoints
    von Stat 1 auf 8. Ohne die Fähigkeit gilt das Grundlimit 5 bzw. 6;
    überzählige Punkte werden als freie Punkte gutgeschrieben.
    """
    staff_type = _int(staff.get("Type"), -1)
    carry_trait = CARRY_TRAIT_BY_TYPE.get(staff_type)
    if carry_trait is None:
        return
    stat = _drinks_stat(staff)
    if stat is None:
        return
    has_trait = carry_trait in _traits(staff)
    max_points = _int(stat.get("MaxPoints"))
    if has_trait and max_points < CARRY_TRAIT_MAX:
        stat["MaxPoints"] = CARRY_TRAIT_MAX
    elif not has_trait and max_points == CARRY_TRAIT_MAX:
        base = CARRY_BASE_MAX_BY_TYPE[staff_type]
        points = _int(stat.get("Points"))
        if points > base:
            stat["Points"] = base
            staff["FreePoints"] = _int(staff.get("FreePoints")) + (points - base)
        stat["MaxPoints"] = base


# --------------------------------------------------------------------------
# Operationen (ändern die übergebenen Daten und liefern eine Meldung)
# --------------------------------------------------------------------------
def op_money(data):
    tavern = data["TavernModelBase"]
    old = tavern.get("money", 0)
    tavern["money"] = MONEY_CHEAT
    return "Geldstand von {} auf {} gesetzt.".format(fmt_int(old), fmt_int(MONEY_CHEAT))


def op_staff_max_level(data, rng=None):
    rng = rng or random.Random()
    staff_list = _staff(data)
    if not staff_list:
        return "Keine Mitarbeiter im Spielstand gefunden."
    days_passed = _section(data, "TimeModel").get("DaysPassed")
    raised, already, bonus = 0, 0, []
    for staff in staff_list:
        level = _int(staff.get("Level"))
        if level >= MAX_STAFF_LEVEL:
            if level > MAX_STAFF_LEVEL:
                staff["Level"] = MAX_STAFF_LEVEL
            already += 1
            continue
        gained = MAX_STAFF_LEVEL - max(level, 0)
        staff["Level"] = MAX_STAFF_LEVEL
        staff["Xp"] = 0
        staff["FreePoints"] = _int(staff.get("FreePoints")) + gained
        staff["Salary"] = _int(staff.get("Salary")) + LEVEL_UP_SALARY * gained
        staff["Mood"] = min(_int(staff.get("Mood")) + LEVEL_UP_MOOD * gained, MAX_MOOD)
        if isinstance(days_passed, int):
            staff["LastDayNumberWhenSalaryWasChanged"] = days_passed
        traits = _traits(staff)
        candidates = [t for t in TRAITS_BY_TYPE.get(_int(staff.get("Type"), -1), ())
                      if t != TRAIT_DOUBLE_XP and t not in traits]
        if candidates:
            new_trait = rng.choice(candidates)
            traits.append(new_trait)
            _sync_carry_stat(staff)
            bonus.append("{}: {}".format(staff.get("Name", "?"), trait_name(new_trait)))
        raised += 1
    lines = ["{} Mitarbeiter auf Stufe 10 (Höchstlevel) gesetzt, {} waren bereits auf Stufe 10.".format(
        raised, already)]
    if raised:
        lines.append("Je Stufe laut Spielmechanik: +1 freier Skillpunkt, +{} Gehalt.".format(LEVEL_UP_SALARY))
    if bonus:
        lines.append("Stufe-10-Bonusfähigkeit: " + "; ".join(bonus))
    return "\n".join(lines)


def op_staff_min_level(data):
    """Setzt Level und Erfahrung zurück, ohne erworbene Werte zu verändern."""
    staff_list = _staff(data)
    if not staff_list:
        return "Keine Mitarbeiter im Spielstand gefunden."
    changed = 0
    for staff in staff_list:
        if _int(staff.get("Level")) != MIN_STAFF_LEVEL or _int(staff.get("Xp")) != 0:
            changed += 1
        staff["Level"] = MIN_STAFF_LEVEL
        staff["Xp"] = 0
    return "{} Mitarbeiter auf Stufe 1 gesetzt ({} bereits auf Stufe 1 ohne Erfahrung).".format(
        changed, len(staff_list) - changed)


def op_staff_max_skills(data):
    staff_list = _staff(data)
    if not staff_list:
        return "Keine Mitarbeiter im Spielstand gefunden."
    changed = 0
    for staff in staff_list:
        _sync_carry_stat(staff)
        touched = False
        for stat in _list(staff, "Stats"):
            if isinstance(stat, dict) and _int(stat.get("Points")) != _int(stat.get("MaxPoints")):
                stat["Points"] = _int(stat.get("MaxPoints"))
                touched = True
        if touched:
            changed += 1
    return "Alle Skills von {} Mitarbeitern auf Maximum gesetzt ({} bereits maximal).".format(
        len(staff_list), len(staff_list) - changed)


def parse_salary(text):
    value = str(text).strip().replace(".", "").replace(" ", "")
    if not value.isdigit():
        raise SaveGameError("Bitte ein ganzzahliges Gehalt zwischen {} und {} eingeben.".format(
            fmt_int(SALARY_MIN), fmt_int(SALARY_MAX)))
    salary = int(value)
    if not SALARY_MIN <= salary <= SALARY_MAX:
        raise SaveGameError("Das Gehalt muss zwischen {} und {} liegen.".format(
            fmt_int(SALARY_MIN), fmt_int(SALARY_MAX)))
    return salary


def op_staff_salary(data, salary):
    staff_list = _staff(data)
    guards = _guards(data)
    if not staff_list and not guards:
        return "Keine Mitarbeiter im Spielstand gefunden."
    for staff in staff_list + guards:
        staff["Salary"] = salary
        staff["SalaryAtStartOfDay"] = salary
    text = "Gehalt von {} Mitarbeitern auf {} gesetzt".format(len(staff_list), fmt_int(salary))
    if guards:
        text += " (zusätzlich {} Wache(n))".format(len(guards))
    return text + "."


def op_staff_traits(data, selections, clear_other=False):
    """selections: Liste von (Id, Type, Name, Menge gewählter Fähigkeiten).

    clear_other entfernt bei einer globalen Abwahl auch nicht auswählbare Altfähigkeiten.
    """
    staff_list = _staff(data)
    updated, unchanged, missing = 0, 0, []
    for staff_id, staff_type, staff_name, selected in selections:
        target = None
        for staff in staff_list:
            if _int(staff.get("Id"), -1) == staff_id and _int(staff.get("Type"), -1) == staff_type:
                target = staff
                break
        if target is None:
            missing.append(staff_name)
            continue
        valid = TRAITS_BY_TYPE.get(staff_type, ())
        current = list(_traits(target))
        result = []
        if not clear_other:
            for trait in current:
                if (trait not in valid or trait in selected) and trait not in result:
                    result.append(trait)
        for trait in valid:
            if trait in selected and trait not in result:
                result.append(trait)
        if result != current:
            target["Traits"] = result
            _sync_carry_stat(target)
            updated += 1
        else:
            unchanged += 1
    text = "Fähigkeiten gespeichert: {} Mitarbeiter geändert, {} unverändert.".format(updated, unchanged)
    if missing:
        text += "\nNicht mehr im Spielstand (übersprungen): " + ", ".join(missing)
    return text


def op_barrels_fill(data):
    barrels = _barrels(data)
    if not barrels:
        return "Keine Getränkefässer im Spielstand gefunden."
    for _bar, info in barrels:
        info["Capacity"] = BARREL_VOLUME
        info["Amount"] = BARREL_VOLUME
    return "{} Fässer auf {} erweitert und vollständig aufgefüllt.".format(len(barrels), fmt_int(BARREL_VOLUME))


def op_barrels_drain(data, amount):
    if amount not in DRAIN_OPTIONS:
        raise SaveGameError("Ungültige Leerungsmenge: {}".format(amount))
    barrels = _barrels(data)
    if not barrels:
        return "Keine Getränkefässer im Spielstand gefunden."
    removed = 0
    for _bar, info in barrels:
        old = _int(info.get("Amount"))
        new = max(old - amount, 0)
        info["Amount"] = new
        removed += old - new
    return "{} Fässer um je bis zu {} geleert (insgesamt {} entnommen).".format(
        len(barrels), fmt_int(amount), fmt_int(removed))


def op_crates_fill(data):
    items = _crate_items(data)
    if not items:
        return "Keine Warenkisten im Spielstand gefunden."
    crates = {id(crate) for crate, _item in items}
    for _crate, item in items:
        item["Max"] = CRATE_VOLUME
        item["Amount"] = CRATE_VOLUME
    return "{} Warenkisten ({} Warenfächer) auf {} erweitert und vollständig aufgefüllt.".format(
        len(crates), len(items), fmt_int(CRATE_VOLUME))


def op_crates_drain(data):
    """Entnimmt aus jedem Warenfach bis zu 1.000 Stück; Kapazität bleibt erhalten."""
    items = _crate_items(data)
    if not items:
        return "Keine Warenkisten im Spielstand gefunden."
    removed = 0
    for _crate, item in items:
        old = max(_int(item.get("Amount")), 0)
        new = max(old - CRATE_DRAIN_AMOUNT, 0)
        item["Amount"] = new
        removed += old - new
    return "{} Warenfächer um je bis zu {} geleert (insgesamt {} entnommen).".format(
        len(items), fmt_int(CRATE_DRAIN_AMOUNT), fmt_int(removed))


def op_foods_set_level(data, stars):
    if type(stars) is not int or not MIN_FOOD_LEVEL <= stars <= MAX_FOOD_LEVEL:
        raise SaveGameError("Die Sternzahl muss zwischen {} und {} liegen.".format(
            MIN_FOOD_LEVEL, MAX_FOOD_LEVEL))
    foods = _section(data, "FoodsModelBase")
    level_keys = _list(foods, "LevelKeys")
    level_values = _list(foods, "LevelValues")
    xp_keys = _list(foods, "XpKeys")
    xp_values = _list(foods, "XpValues")
    count = min(len(level_keys), len(level_values))
    if not count:
        return "Keine Speisen im Spielstand gefunden."
    for i in range(count):
        level_values[i] = stars
    for i in range(min(len(xp_keys), len(xp_values))):
        xp_values[i] = 0
    unit = "Stern" if stars == 1 else "Sterne"
    maximum = " (Maximum)" if stars == MAX_FOOD_LEVEL else ""
    return "{} Speisen auf {} {}{} gesetzt.".format(count, stars, unit, maximum)


def op_foods_max(data):
    """Kompatibler Aufruf für die bisherige 5-Sterne-Aktion."""
    return op_foods_set_level(data, MAX_FOOD_LEVEL)


# --------------------------------------------------------------------------
# Ansichten für die GUI
# --------------------------------------------------------------------------
def summarize(data):
    tavern = data["TavernModelBase"]
    barrels = _barrels(data)
    foods = _section(data, "FoodsModelBase")
    levels = _list(foods, "LevelValues")
    crates = _list(foods, "CrateInfos")
    return {
        "tavern": str(tavern.get("TavernName", "")),
        "money": tavern.get("money", 0),
        "version": data.get("LatestSaveFileVersion", "?"),
        "staff": len(_staff(data)),
        "guards": len(_guards(data)),
        "barrels": len(barrels),
        "crates": len(crates),
        "foods_total": len(levels),
        "foods_max": sum(1 for v in levels if _int(v) >= MAX_FOOD_LEVEL),
    }


def staff_rows(data):
    rows = []
    for staff in _staff(data):
        staff_type = _int(staff.get("Type"), -1)
        traits = [t for t in _traits(staff) if isinstance(t, int)]
        valid = TRAITS_BY_TYPE.get(staff_type, ())
        stats = [s for s in _list(staff, "Stats") if isinstance(s, dict)]
        rows.append({
            "id": _int(staff.get("Id"), -1),
            "type": staff_type,
            "type_name": staff_type_name(staff_type),
            "name": str(staff.get("Name", "?")),
            "level": _int(staff.get("Level")) + 1,
            "salary": _int(staff.get("Salary")),
            "skills": "{}/{}".format(sum(_int(s.get("Points")) for s in stats),
                                     sum(_int(s.get("MaxPoints")) for s in stats)),
            "traits": traits,
            "valid": valid,
            "other": [t for t in traits if t not in valid],
        })
    rows.sort(key=lambda r: (r["type"], r["name"].lower(), r["id"]))
    return rows


def barrel_rows(data):
    return [{
        "bar": bar.get("Id", "?"),
        "drink": drink_name(_int(info.get("DrinkType"))),
        "amount": _int(info.get("Amount")),
        "capacity": _int(info.get("Capacity")),
    } for bar, info in _barrels(data)]


def crate_rows(data):
    return [{
        "crate": crate.get("Id", "?"),
        "item": ingredient_name(_int(item.get("Type"))),
        "amount": _int(item.get("Amount")),
        "max": _int(item.get("Max")),
    } for crate, item in _crate_items(data)]


def food_rows(data):
    foods = _section(data, "FoodsModelBase")
    level_keys = _list(foods, "LevelKeys")
    level_values = _list(foods, "LevelValues")
    xp_keys = _list(foods, "XpKeys")
    xp_values = _list(foods, "XpValues")
    rows = []
    for key, level in zip(level_keys, level_values):
        food_id = _int(key)
        rows.append({"id": food_id, "name": food_name(food_id), "level": _int(level), "xp": 0})
    rows.sort(key=lambda r: r["id"])
    # Zwei direkt sortierte Listen abgleichen statt je Speise alle XP zu durchsuchen.
    # Kein Cache und keine separate Nachschlagetabelle; gleiche XP-Schlüssel behalten
    # durch die stabile Sortierung die ursprüngliche Reihenfolge.
    xp_entries = sorted(zip(xp_keys, xp_values), key=lambda pair: _int(pair[0]))
    pos = 0
    for row in rows:
        while pos < len(xp_entries) and _int(xp_entries[pos][0]) < row["id"]:
            pos += 1
        if pos < len(xp_entries) and _int(xp_entries[pos][0]) == row["id"]:
            row["xp"] = _int(xp_entries[pos][1])
    return rows


def build_view(doc):
    """Alle Anzeigedaten aus einem frisch geladenen Spielstand."""
    data = doc.data
    return {
        "summary": summarize(data),
        "staff": staff_rows(data),
        "barrels": barrel_rows(data),
        "crates": crate_rows(data),
        "foods": food_rows(data),
        "state": file_state(doc.path),
    }
