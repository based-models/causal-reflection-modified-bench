"""Surface-modified τ² airline domain.

The whole database is relabeled, not only the subset. Flights, users, and
reservations are shared, so a partial rename would make the subset's tool
calls miss. Policy rules, prices, cabin, membership, and insurance stay.
The calendar moves by one day and stays inside May 2024: the airline tool
hardcodes ``2024-05-`` when it searches an overnight connection, so a larger
shift would make some solution paths unsolvable.
"""

from __future__ import annotations

import json
import random
import re
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path

from modified_bench.paraphrase import move_first_sentence_last, paraphrase_airline
from modified_bench.paths import (
    AIRLINE_DATA,
    AIRLINE_DATE_SHIFT_DAYS,
    AIRLINE_DOMAIN,
    AIRLINE_SUBSET_FILE,
    AIRLINE_TASKS,
    SEED,
    TAU_DATA_ORIGINAL,
)

AIRPORTS = [
    ("SFO", "San Francisco"),
    ("JFK", "New York"),
    ("LAX", "Los Angeles"),
    ("ORD", "Chicago"),
    ("DFW", "Dallas"),
    ("DEN", "Denver"),
    ("SEA", "Seattle"),
    ("ATL", "Atlanta"),
    ("MIA", "Miami"),
    ("BOS", "Boston"),
    ("PHX", "Phoenix"),
    ("IAH", "Houston"),
    ("LAS", "Las Vegas"),
    ("MCO", "Orlando"),
    ("EWR", "Newark"),
    ("CLT", "Charlotte"),
    ("MSP", "Minneapolis"),
    ("DTW", "Detroit"),
    ("PHL", "Philadelphia"),
    ("LGA", "LaGuardia"),
]

FIRST_NAMES = [
    "Nora", "Elena", "Jonah", "Priya", "Marcus", "Helena", "Owen", "Leila",
    "Hugo", "Sable", "Nina", "Felix", "Ada", "Rohan", "Iris", "Theo",
    "Freya", "Luca", "Mina", "Oscar", "Nadia", "Ellis", "Clara", "Rohan",
    "Vera", "Jonas", "Esme", "Arun", "Lila", "Caleb",
]
LAST_NAMES = [
    "Cho", "Navarro", "Okoye", "Berg", "Sato", "Ibrahim", "Kowalski", "Moreau",
    "Haddad", "Vogel", "Abebe", "Petrov", "Quinn", "Duarte", "Nielsen", "Rahman",
    "Okafor", "Park", "Weiss", "Almeida", "Novak", "Farouk", "Brennan", "Khoury",
    "Lindholm", "Mwangi", "Costa", "Adler", "Benson", "Yilmaz",
]

DATE_RE = re.compile(r"^(20\d{2}-\d{2}-\d{2})$")
DATE_IN_TEXT = re.compile(r"20\d{2}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2})?")
SPOKEN_MAY = re.compile(r"\bMay\s+(\d{1,2})(st|nd|rd|th)?\b")
USER_ID_RE = re.compile(r"^[a-z]+_[a-z]+_\d+$")

INSTRUCTION_FIELDS = ("task_instructions", "reason_for_call", "known_info", "unknown_info")


def _shift_date(value: str, days: int = AIRLINE_DATE_SHIFT_DAYS) -> str:
    if "T" in value:
        day, _, clock = value.partition("T")
        shifted = datetime.strptime(day, "%Y-%m-%d") + timedelta(days=days)
        return shifted.strftime("%Y-%m-%d") + "T" + clock
    shifted = datetime.strptime(value, "%Y-%m-%d") + timedelta(days=days)
    return shifted.strftime("%Y-%m-%d")


def _ordinal(day: int) -> str:
    if 10 <= day % 100 <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")


def _shift_spoken_may(text: str, days: int = AIRLINE_DATE_SHIFT_DAYS) -> str:
    """Move ``May 10`` / ``May 22nd`` with the calendar. The task text only uses May."""

    def repl(match: re.Match[str]) -> str:
        day = int(match.group(1)) + days
        if day > 31:
            raise ValueError(f"spoken May date {match.group(0)} leaves the month")
        if match.group(2):
            return f"May {day}{_ordinal(day)}"
        return f"May {day}"

    return SPOKEN_MAY.sub(repl, text)


def _shift_dates_in_text(text: str, days: int = AIRLINE_DATE_SHIFT_DAYS) -> str:
    def repl(match: re.Match[str]) -> str:
        return _shift_date(match.group(0), days)

    return DATE_IN_TEXT.sub(repl, text)


def _bounded(text: str, index: int, old: str) -> bool:
    if not text.startswith(old, index):
        return False
    before = text[index - 1] if index else ""
    after_at = index + len(old)
    after = text[after_at] if after_at < len(text) else ""
    if before.isalnum() or before == "_":
        return False
    if after.isalnum() or after == "_":
        return False
    return True


def apply_pairs(text: str, pairs: list[tuple[str, str]]) -> str:
    ordered = sorted(((old, new) for old, new in pairs if old and old != new), key=lambda item: len(item[0]), reverse=True)
    if not ordered or not text:
        return text
    by_first: dict[str, list[tuple[str, str]]] = {}
    for old, new in ordered:
        by_first.setdefault(old[0], []).append((old, new))
    out: list[str] = []
    index = 0
    while index < len(text):
        matched = None
        for old, new in by_first.get(text[index], ()):
            if _bounded(text, index, old):
                matched = (old, new)
                break
        if matched is None:
            out.append(text[index])
            index += 1
            continue
        out.append(matched[1])
        index += len(matched[0])
    return "".join(out)


def _name_pool(rng: random.Random) -> list[tuple[str, str]]:
    pairs = []
    seen = set()
    for first in FIRST_NAMES:
        for last in LAST_NAMES:
            key = (first, last)
            if key in seen:
                continue
            seen.add(key)
            pairs.append(key)
    rng.shuffle(pairs)
    return pairs


def _build_maps(db: dict) -> dict:
    rng = random.Random(SEED)
    code_shift = 7
    codes = [code for code, _city in AIRPORTS]
    cities = {code: city for code, city in AIRPORTS}
    code_map = {code: codes[(index + code_shift) % len(codes)] for index, code in enumerate(codes)}
    city_map = {cities[code]: cities[code_map[code]] for code in codes}

    flight_map = {number: "VXR" + number[3:] for number in db["flights"] if number.startswith("HAT")}
    if len(flight_map) != len(db["flights"]):
        raise SystemExit("Expected every flight number to start with HAT")

    res_ids = list(db["reservations"])
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    used_res = set()
    res_map: dict[str, str] = {}
    for old in res_ids:
        while True:
            new = "".join(rng.choice(alphabet) for _ in range(6))
            if new not in used_res and new not in db["reservations"] and not new.startswith("HAT") and not new.startswith("VXR"):
                used_res.add(new)
                res_map[old] = new
                break

    pool = _name_pool(rng)
    pool_at = 0
    user_map: dict[str, str] = {}
    name_map: dict[str, str] = {}
    person_map: dict[tuple[str, str], tuple[str, str]] = {}
    names_by_new_id: dict[str, tuple[str, str]] = {}
    old_name_by_new_id: dict[str, tuple[str, str]] = {}
    email_map: dict[str, str] = {}
    full_names: dict[str, list[str]] = {}
    for user_id, user in db["users"].items():
        full = f"{user['name']['first_name']} {user['name']['last_name']}"
        full_names.setdefault(full, []).append(user_id)
    taken_ids = set()
    for user_id, user in db["users"].items():
        digits = user_id.rsplit("_", 1)[-1]
        first = user["name"]["first_name"]
        last = user["name"]["last_name"]
        new_id = ""
        new_first = first
        new_last = last
        while pool_at < len(pool):
            new_first, new_last = pool[pool_at]
            pool_at += 1
            candidate = f"{new_first}_{new_last}_{digits}".lower()
            if candidate not in taken_ids and candidate not in db["users"]:
                new_id = candidate
                taken_ids.add(candidate)
                break
        if not new_id:
            raise SystemExit("Ran out of replacement names")
        user_map[user_id] = new_id
        names_by_new_id[new_id] = (new_first, new_last)
        old_name_by_new_id[new_id] = (first, last)
        full = f"{first} {last}"
        if len(full_names[full]) == 1:
            name_map[full] = f"{new_first} {new_last}"
            person_map[(first, last)] = (new_first, new_last)
        email = user.get("email") or ""
        local, sep, domain = email.partition("@")
        prefix = f"{first}.{last}".lower()
        if sep and local.lower().startswith(prefix):
            email_map[email] = f"{new_first}.{new_last}{local[len(prefix):]}@{domain}".lower()

    if set(flight_map) & set(res_map):
        raise SystemExit("Flight numbers and reservation ids overlap")

    sfo_city = city_map["San Francisco"]
    jfk_city = city_map["New York"]
    aliases = [
        ("sf to ny", f"{sfo_city} to {jfk_city}"),
        ("SF to NY", f"{sfo_city} to {jfk_city}"),
        ("from NY", f"from {jfk_city}"),
    ]
    pairs: list[tuple[str, str]] = []
    pairs.extend(aliases)
    pairs.extend(name_map.items())
    pairs.extend(email_map.items())
    pairs.extend(user_map.items())
    pairs.extend(flight_map.items())
    pairs.extend(res_map.items())
    pairs.extend(city_map.items())
    pairs.extend(code_map.items())
    exact = {}
    exact.update(email_map)
    exact.update(user_map)
    exact.update(flight_map)
    exact.update(res_map)
    exact.update(city_map)
    exact.update(code_map)
    return {
        "code_map": code_map,
        "city_map": city_map,
        "flight_map": flight_map,
        "reservation_map": res_map,
        "user_map": user_map,
        "name_map": name_map,
        "person_map": person_map,
        "names_by_new_id": names_by_new_id,
        "old_name_by_new_id": old_name_by_new_id,
        "email_map": email_map,
        "pairs": pairs,
        "exact": exact,
        "date_shift_days": AIRLINE_DATE_SHIFT_DAYS,
        "seed": SEED,
        "carrier": {"from": "HAT", "to": "VXR"},
        "airport_rotation": code_shift,
    }


def _transform_key(key: str, maps: dict) -> str:
    if key in maps["user_map"]:
        return maps["user_map"][key]
    if key in maps["reservation_map"]:
        return maps["reservation_map"][key]
    if key in maps["flight_map"]:
        return maps["flight_map"][key]
    if DATE_RE.fullmatch(key):
        return _shift_date(key)
    return key


def _transform_string(value: str, maps: dict, *, prose: bool) -> str:
    exact = maps["exact"]
    if value in exact:
        replaced = exact[value]
    elif prose and (" " in value or "_" in value or "@" in value):
        replaced = apply_pairs(value, maps["pairs"])
    else:
        replaced = value
    if DATE_IN_TEXT.search(replaced):
        replaced = _shift_dates_in_text(replaced)
    if "May " in replaced:
        replaced = _shift_spoken_may(replaced)
    return replaced


def _transform(obj, maps: dict, *, prose: bool):
    if isinstance(obj, dict):
        return {
            _transform_key(str(key), maps): _transform(value, maps, prose=prose)
            for key, value in obj.items()
        }
    if isinstance(obj, list):
        return [_transform(item, maps, prose=prose) for item in obj]
    if isinstance(obj, str):
        return _transform_string(obj, maps, prose=prose)
    return obj


def _apply_person_names(db: dict, maps: dict) -> None:
    """Account-holder names are separate fields, so the prose replacer never sees them."""
    names_by_new_id = maps["names_by_new_id"]
    old_by_new = maps["old_name_by_new_id"]
    for user in db["users"].values():
        new_name = names_by_new_id.get(user["user_id"])
        old_name = old_by_new.get(user["user_id"])
        if new_name:
            user["name"]["first_name"], user["name"]["last_name"] = new_name
        if not old_name or not new_name:
            continue
        for passenger in user.get("saved_passengers") or []:
            if (passenger.get("first_name"), passenger.get("last_name")) == old_name:
                passenger["first_name"], passenger["last_name"] = new_name
    for reservation in db["reservations"].values():
        old_name = old_by_new.get(reservation.get("user_id"))
        new_name = names_by_new_id.get(reservation.get("user_id"))
        if not old_name or not new_name:
            continue
        for passenger in reservation.get("passengers") or []:
            if (passenger.get("first_name"), passenger.get("last_name")) == old_name:
                passenger["first_name"], passenger["last_name"] = new_name


def _fix_shared_names_in_tasks(tasks: list[dict], original_tasks: list[dict], maps: dict, original_db: dict) -> None:
    """Duplicate display names are not replaced globally. Fix them per task."""
    users = original_db["users"]
    for task, original in zip(tasks, original_tasks):
        blob = json.dumps(original)
        mentioned = [user_id for user_id in maps["user_map"] if user_id in blob]
        by_name: dict[str, list[str]] = {}
        for user_id in mentioned:
            user = users[user_id]
            full = f"{user['name']['first_name']} {user['name']['last_name']}"
            by_name.setdefault(full, []).append(user_id)
        pairs = []
        for full, user_ids in by_name.items():
            if full in maps["name_map"] or len(user_ids) != 1:
                continue
            new_first, new_last = maps["names_by_new_id"][maps["user_map"][user_ids[0]]]
            pairs.append((full, f"{new_first} {new_last}"))
        if not pairs:
            continue
        _replace_strings(task, pairs)


def _replace_strings(obj, pairs: list[tuple[str, str]]):
    if isinstance(obj, dict):
        for key, value in obj.items():
            obj[key] = _replace_strings(value, pairs)
        return obj
    if isinstance(obj, list):
        for index, value in enumerate(obj):
            obj[index] = _replace_strings(value, pairs)
        return obj
    if isinstance(obj, str):
        return apply_pairs(obj, pairs)
    return obj


def _rename_action_passengers(task: dict, maps: dict) -> None:
    """Passenger records store first and last name apart, so phrase replacement misses them."""
    names_by_new_id = maps["names_by_new_id"]
    old_by_new = maps["old_name_by_new_id"]

    def walk(obj, owner: str | None = None):
        if isinstance(obj, dict):
            user_id = obj.get("user_id")
            if isinstance(user_id, str) and user_id in names_by_new_id:
                owner = user_id
            if owner and {"first_name", "last_name", "dob"} <= obj.keys():
                if (obj.get("first_name"), obj.get("last_name")) == old_by_new[owner]:
                    obj["first_name"], obj["last_name"] = names_by_new_id[owner]
            for value in obj.values():
                walk(value, owner)
        elif isinstance(obj, list):
            for value in obj:
                walk(value, owner)

    walk(task)


def _rewrite_user_text(task: dict) -> None:
    instructions = task.get("user_scenario", {}).get("instructions") or {}
    for field in ("reason_for_call", "known_info"):
        value = instructions.get(field)
        if isinstance(value, str) and value.strip():
            instructions[field] = move_first_sentence_last(value)
    for field in INSTRUCTION_FIELDS:
        value = instructions.get(field)
        if isinstance(value, str) and value.strip():
            instructions[field] = paraphrase_airline(value)
    description = task.setdefault("description", {})
    notes = description.get("notes") or ""
    marker = f"surface-modified seed {SEED}"
    description["notes"] = marker if not notes else f"{notes} | {marker}"


def _source_domain(source: Path) -> Path:
    return source / "tau2" / "domains" / "airline"


def generate(source: Path | None = None, dest_domain: Path | None = None) -> Path:
    source = source or TAU_DATA_ORIGINAL
    dest_domain = dest_domain or AIRLINE_DOMAIN
    src = _source_domain(source)
    db = json.loads((src / "db.json").read_text(encoding="utf-8"))
    tasks = json.loads((src / "tasks.json").read_text(encoding="utf-8"))
    policy = (src / "policy.md").read_text(encoding="utf-8")
    split = json.loads((src / "split_tasks.json").read_text(encoding="utf-8"))
    maps = _build_maps(db)
    modified_db = _transform(db, maps, prose=False)
    _apply_person_names(modified_db, maps)
    modified_tasks = _transform(deepcopy(tasks), maps, prose=True)
    _fix_shared_names_in_tasks(modified_tasks, tasks, maps, db)
    for task in modified_tasks:
        _rename_action_passengers(task, maps)
        _rewrite_user_text(task)
    modified_policy = _shift_dates_in_text(policy)

    dest_domain.mkdir(parents=True, exist_ok=True)
    (dest_domain / "db.json").write_text(json.dumps(modified_db, indent=2) + "\n", encoding="utf-8")
    (dest_domain / "tasks.json").write_text(json.dumps(modified_tasks, indent=2) + "\n", encoding="utf-8")
    (dest_domain / "policy.md").write_text(modified_policy, encoding="utf-8")
    (dest_domain / "split_tasks.json").write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    serializable = {
        "seed": SEED,
        "date_shift_days": AIRLINE_DATE_SHIFT_DAYS,
        "carrier": maps["carrier"],
        "airport_rotation": maps["airport_rotation"],
        "code_map": maps["code_map"],
        "city_map": maps["city_map"],
        "n_flights": len(maps["flight_map"]),
        "n_reservations": len(maps["reservation_map"]),
        "n_users": len(maps["user_map"]),
        "n_renamed_display_names": len(maps["name_map"]),
        "subset": AIRLINE_TASKS,
        "prices_unchanged": True,
        "policy_rules_unchanged": True,
    }
    map_path = dest_domain.parents[3] / "surface_map.json"
    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(json.dumps(serializable, indent=2) + "\n", encoding="utf-8")
    # The harness reads TAU2_DATA_DIR as the parent of tau2/.
    AIRLINE_DATA.mkdir(parents=True, exist_ok=True)
    AIRLINE_SUBSET_FILE.parent.mkdir(parents=True, exist_ok=True)
    return AIRLINE_DATA


def _action_names(task: dict) -> list[str]:
    actions = (task.get("evaluation_criteria") or {}).get("actions") or []
    return [action["name"] for action in actions]


def _passengers(action: dict) -> list[dict]:
    found = []

    def walk(obj):
        if isinstance(obj, dict):
            if "first_name" in obj and "last_name" in obj and "dob" in obj:
                found.append(obj)
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(action.get("arguments") or {})
    return found


def _check_account_holder_passengers(task_id, original_actions, modified_actions, original_db, modified_db, user_map, errors) -> None:
    """The booked account holder must keep the renamed profile, not the old display name."""
    for old_action, new_action in zip(original_actions, modified_actions):
        old_user = (old_action.get("arguments") or {}).get("user_id")
        new_user = (new_action.get("arguments") or {}).get("user_id")
        if not old_user or old_user not in original_db["users"]:
            continue
        old_profile = original_db["users"][old_user]["name"]
        old_full = (old_profile["first_name"], old_profile["last_name"])
        if new_user not in modified_db["users"]:
            errors.append(f"task {task_id}: remapped user {new_user} missing")
            continue
        new_profile = modified_db["users"][new_user]["name"]
        new_full = (new_profile["first_name"], new_profile["last_name"])
        if user_map.get(old_user) != new_user:
            errors.append(f"task {task_id}: user map mismatch for {old_user}")
        for old_person, new_person in zip(_passengers(old_action), _passengers(new_action)):
            if (old_person["first_name"], old_person["last_name"]) != old_full:
                continue
            if (new_person["first_name"], new_person["last_name"]) != new_full:
                errors.append(
                    f"task {task_id}: account-holder passenger stayed "
                    f"{old_person['first_name']} {old_person['last_name']} "
                    f"instead of {new_full[0]} {new_full[1]}"
                )


def validate(source: Path | None = None, dest_domain: Path | None = None) -> list[str]:
    source = source or TAU_DATA_ORIGINAL
    dest_domain = dest_domain or AIRLINE_DOMAIN
    errors: list[str] = []
    src = _source_domain(source)
    original_tasks = {task["id"]: task for task in json.loads((src / "tasks.json").read_text(encoding="utf-8"))}
    modified_tasks = {task["id"]: task for task in json.loads((dest_domain / "tasks.json").read_text(encoding="utf-8"))}
    original_db = json.loads((src / "db.json").read_text(encoding="utf-8"))
    modified_db = json.loads((dest_domain / "db.json").read_text(encoding="utf-8"))
    policy = (dest_domain / "policy.md").read_text(encoding="utf-8")
    original_policy = (src / "policy.md").read_text(encoding="utf-8")
    surface = json.loads((dest_domain.parents[3] / "surface_map.json").read_text(encoding="utf-8"))

    if "2024-05-16 15:00:00 EST" not in policy:
        errors.append("policy clock was not shifted to 2024-05-16")
    if "50 dollars" not in policy or "30 dollars" not in policy:
        errors.append("policy fee constants changed")
    for level in ("regular", "silver", "gold"):
        if level not in policy:
            errors.append(f"policy missing membership level {level}")
    # Rules other than the clock line should match once the date is restored.
    restored = policy.replace("2024-05-16", "2024-05-15")
    if restored != original_policy:
        errors.append("policy text changed beyond the clock date")

    if any(number.startswith("HAT") for number in modified_db["flights"]):
        errors.append("HAT flight numbers remain")
    if len(modified_db["flights"]) != len(original_db["flights"]):
        errors.append("flight count changed")
    if len(modified_db["users"]) != len(original_db["users"]):
        errors.append("user count changed")
    if len(modified_db["reservations"]) != len(original_db["reservations"]):
        errors.append("reservation count changed")

    code_map = surface["code_map"]
    inverse_code = {new: old for old, new in code_map.items()}
    for new_number, flight in modified_db["flights"].items():
        if not new_number.startswith("VXR"):
            errors.append(f"unexpected flight number {new_number}")
            break
        old_number = "HAT" + new_number[3:]
        old = original_db["flights"][old_number]
        if inverse_code.get(flight["origin"]) != old["origin"] or inverse_code.get(flight["destination"]) != old["destination"]:
            errors.append(f"{new_number}: airport relabel is not the rotation")
            break
        old_dates = set(old["dates"])
        new_dates = {_shift_date(day, -AIRLINE_DATE_SHIFT_DAYS) for day in flight["dates"]}
        if old_dates != new_dates:
            errors.append(f"{new_number}: date shift is not uniform")
            break
        for new_day, status in flight["dates"].items():
            old_day = _shift_date(new_day, -AIRLINE_DATE_SHIFT_DAYS)
            old_status = old["dates"][old_day]
            if status.get("status") != old_status.get("status"):
                errors.append(f"{new_number}: status changed")
                break
            if status.get("prices") != old_status.get("prices"):
                errors.append(f"{new_number}: prices changed")
                break

    user_map: dict[str, str] = {}
    # Payment method ids are not relabeled, so they identify a user across the rename.
    by_payment = {}
    for user in original_db["users"].values():
        payment_ids = tuple(sorted(user["payment_methods"]))
        by_payment[payment_ids] = user
    seen_payments = set()
    for user in modified_db["users"].values():
        payment_ids = tuple(sorted(user["payment_methods"]))
        if payment_ids in seen_payments:
            errors.append("payment-method identity collided")
            break
        seen_payments.add(payment_ids)
        old = by_payment.get(payment_ids)
        if old is None:
            errors.append("modified user has no original payment identity")
            break
        if user["membership"] != old["membership"]:
            errors.append(f"{user['user_id']}: membership changed")
            break
        if user["user_id"] == old["user_id"]:
            errors.append(f"{old['user_id']}: user id was not relabeled")
            break
        user_map[old["user_id"]] = user["user_id"]

    for task_id, original in original_tasks.items():
        modified = modified_tasks[task_id]
        if _action_names(original) != _action_names(modified):
            errors.append(f"task {task_id}: tool sequence changed")
        original_info = (original.get("evaluation_criteria") or {}).get("communicate_info") or []
        modified_info = (modified.get("evaluation_criteria") or {}).get("communicate_info") or []
        if original_info != modified_info:
            errors.append(f"task {task_id}: communicate_info changed ({original_info} vs {modified_info})")
        original_actions = (original.get("evaluation_criteria") or {}).get("actions") or []
        modified_actions = (modified.get("evaluation_criteria") or {}).get("actions") or []
        for old_action, new_action in zip(original_actions, modified_actions):
            old_args = old_action.get("arguments") or {}
            new_args = new_action.get("arguments") or {}
            if set(old_args) != set(new_args):
                errors.append(f"task {task_id}: action argument keys changed")
                continue
            for key, value in old_args.items():
                new_value = new_args.get(key)
                if key == "user_id" and new_value != user_map.get(value, value):
                    errors.append(f"task {task_id}: user_id argument was not remapped")
                if key == "reservation_id" and new_value == value:
                    errors.append(f"task {task_id}: reservation id was not remapped")
                if isinstance(value, str) and key in {"origin", "destination"} and new_value != code_map.get(value, value):
                    errors.append(f"task {task_id}: airport argument {key} was not rotated")
        _check_account_holder_passengers(task_id, original_actions, modified_actions, original_db, modified_db, user_map, errors)
        if task_id in AIRLINE_TASKS:
            text = json.dumps(modified["user_scenario"])
            original_text = json.dumps(original["user_scenario"])
            if text == original_text:
                errors.append(f"task {task_id}: user scenario was not changed")
            for action in modified_actions:
                args = action.get("arguments") or {}
                if "user_id" in args and args["user_id"] not in modified_db["users"]:
                    errors.append(f"task {task_id}: user_id missing from db")
                if "reservation_id" in args and args["reservation_id"] not in modified_db["reservations"]:
                    errors.append(f"task {task_id}: reservation_id missing from db")
                if "flight_number" in args and args["flight_number"] not in modified_db["flights"]:
                    errors.append(f"task {task_id}: flight missing from db")
    return errors
