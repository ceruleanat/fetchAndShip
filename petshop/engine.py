# fetch-and-ship/petshop/engine.py
"""Packs a visitor's box, names what is wrong with it and ships it.

Nothing is stored: a visitor's whole session is a list of edits, replayed on a fresh store each time.
"""
import re

from petshop import store

REPEAT_DAYS = 7
MAX_TEXT = 60
MAX_TICKET = 20
AS_IS = "Send it as is"
# Every kind of problem in the order a visitor sees them: its skip button, and the line a skipped one leaves.
PROBLEMS = {
    "allergy": (AS_IS, "The allergy: sending it as is."),
    "repeat": (AS_IS, "The same food again: sending it as is."),
    "apartment": (None, None),
    "home": ("Send two boxes", "Sending two boxes to one home."),
}
NOT_UNDERSTOOD = "Fetch & Ship couldn't follow that. Try again?"


class EditError(ValueError):
    """An edit the demo does not understand; the message is written for the visitor."""


class Session:
    """One visitor's store and the box they are packing."""

    def __init__(self):
        self.customers, self.boxes = store.new_store()
        self.shipment, self.shipments = [], 0
        self.empty()

    def empty(self):
        self.chosen, self.items, self.need, self.ticket = [], set(), None, ""
        self.skipped, self.together = set(), set()


def _when(days):
    if days < 2:
        return ("today", "yesterday")[days]
    if days < 14:
        return f"{days} days ago"
    return f"{days // 7} weeks ago" if days < 60 else f"{days // 30} months ago"


def _street(customer):
    apartment = customer.get("apartment")
    return customer["street"] + (f", Apt {apartment}" if apartment else "")


def _names(items):
    """Item names as one phrase, in the order the page lists them, however they were ticked."""
    return ", ".join(item["name"] for key, item in store.ITEMS.items() if key in items).capitalize()


def _past(session, who):
    return [box for box in session.boxes if who in box["customers"]]


def _swap(session, item):
    """The first item of the same group that every chosen pet can have; None when it is already in the box."""
    allergies = {session.customers[who].get("allergy") for who in session.chosen}
    group = store.ITEMS[item]["group"]
    other = next((key for key, each in store.ITEMS.items()
                  if each["group"] == group and not allergies & set(each["has"])), None)
    return None if other in session.items else other


def _homes(session):
    homes = {}
    for who in session.chosen:
        homes.setdefault(_street(session.customers[who]), []).append(who)
    return ["+".join(sorted(people)) for people in homes.values() if len(people) > 1]


def _people(session, home):
    return [session.customers[who]["name"] for who in home.split("+")]


def _allergies(session):
    for who in session.chosen:
        customer = session.customers[who]
        for key, item in store.ITEMS.items():
            if key in session.items and customer.get("allergy") in item["has"]:
                other = _swap(session, key)
                fix = f"Swap for {store.ITEMS[other]['short']}" if other else "Take it out"
                yield {"id": f"allergy:{who}:{key}", "who": customer["pet"], "item": key, "fix": fix,
                       "title": f"{customer['pet']} can’t have {customer['allergy']}.",
                       "text": f"The {item['noun']} is made with it."}


def _repeats(session):
    if session.need == "replacement":
        return
    for who in session.chosen:
        pet = session.customers[who]["pet"]
        for key, item in store.ITEMS.items():
            if key not in session.items or item["group"] != "Food":
                continue
            box = next((box for box in _past(session, who) if key in box["items"]), None)
            if box and box["days"] < REPEAT_DAYS:
                went = f"A {item['pack']} went out" if len(session.chosen) == 1 else f"{pet} was sent a {item['pack']}"
                yield {"id": f"repeat:{who}:{key}", "who": pet, "item": key, "fix": "Take it out",
                       "title": f"{went} {_when(box['days'])}.",
                       "text": "Still on its way." if box["status"] == "On its way" else f"{box['status']}."}


def _apartments(session):
    for who in session.chosen:
        customer = session.customers[who]
        if customer.get("building") and not customer.get("apartment"):
            yield {"id": f"apartment:{who}", "who": customer["name"], "item": None, "fix": "Save",
                   "title": "Which apartment?", "text": f"{customer['street']} is a building."}


def _shared_homes(session):
    for home in _homes(session):
        if home not in session.together:
            people = " and ".join(_people(session, home))
            title = "These two" if len(session.chosen) == 2 else people
            yield {"id": f"home:{home}", "who": people, "item": None, "fix": "Pack them together",
                   "title": f"{title} share a home.", "text": "One box saves a trip."}


def _all_problems(session):
    """Every problem with the box, skipped ones included; an empty box has none yet."""
    if not session.chosen or not session.items:
        return []
    found = [*_allergies(session), *_repeats(session), *_apartments(session), *_shared_homes(session)]
    return [{**problem, "kind": problem["id"].split(":")[0],
             "skip": PROBLEMS[problem["id"].split(":")[0]][0]} for problem in found]


def _open_problems(session):
    return [problem for problem in _all_problems(session) if problem["id"] not in session.skipped]


def _text(edit, field, longest, refusal):
    value = edit.get(field)
    text = " ".join(value.split()) if isinstance(value, str) else None
    if text is None or len(text) > longest or not text.isprintable():
        raise EditError(refusal)
    return text


def _known(edit, field, choices):
    value = edit.get(field)
    if not isinstance(value, str) or value not in choices:
        raise EditError(NOT_UNDERSTOOD)
    return value


def _find(session, edit):
    text = _text(edit, "text", MAX_TEXT, f"A name is at most {MAX_TEXT} letters.").casefold()
    if not text:
        raise EditError("Type a name or a tracking number first.")
    found = [who for box in session.boxes if f"ze-{box['number']}" == text for who in box["customers"]]
    if not found:
        found = [who for who, customer in session.customers.items()
                 if f" {customer['name']}".casefold().find(f" {text}") >= 0]
    if not found:
        raise EditError("Nobody by that name yet.")
    session.chosen += [who for who in found if who not in session.chosen]


def _remove(session, edit):
    session.chosen.remove(_known(edit, "customer", session.chosen))


def _pick_need(session, edit):
    need = _known(edit, "need", store.NEEDS)
    if not session.chosen:
        raise EditError("Pick a customer first.")
    first = session.chosen[0]
    customer = session.customers[first]
    session.need = need
    session.items = set({
        "food": lambda: [customer["food"]],
        "kit": lambda: [customer["food"], *store.KITS[customer["kind"]]],
        "treats": lambda: store.TREATS_AND_TOYS,
        "medicine": lambda: [customer["medicine"]],
        "replacement": lambda: _past(session, first)[0]["items"],
    }[need]())


def _tick(session, edit):
    item = _known(edit, "item", store.ITEMS)
    if not isinstance(edit.get("on"), bool):
        raise EditError(NOT_UNDERSTOOD)
    (session.items.add if edit["on"] else session.items.discard)(item)


def _set_ticket(session, edit):
    session.ticket = _text(edit, "value", MAX_TICKET, f"A ticket number is at most {MAX_TICKET} letters and numbers.")


def _open_problem(session, edit):
    problem = next((each for each in _open_problems(session) if each["id"] == edit.get("problem")), None)
    if not problem:
        raise EditError("That problem is already sorted out.")
    return problem


def _fix(session, edit):
    problem = _open_problem(session, edit)
    if problem["kind"] == "home":
        session.together.add(problem["id"].split(":")[1])
    elif problem["kind"] == "apartment":
        value = _text(edit, "value", 8, "An apartment number is at most 8 letters and numbers.")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]*", value):
            raise EditError("Type the apartment number, like 4B.")
        session.customers[problem["id"].split(":")[1]]["apartment"] = value
    else:
        other = _swap(session, problem["item"]) if problem["kind"] == "allergy" else None
        session.items.discard(problem["item"])
        session.items.update([other] if other else [])


def _skip(session, edit):
    problem = _open_problem(session, edit)
    if not problem["skip"]:
        raise EditError("This box can't go without an apartment number.")
    session.skipped.add(problem["id"])


def _undo(session, edit):
    undone = _known(edit, "problem", {"together", *session.skipped})
    if undone == "together":
        session.together.clear()
    session.skipped.discard(undone)


def _ship(session, edit):
    if not session.chosen or not session.items:
        raise EditError("Tick something to pack first.")
    if _open_problems(session):
        raise EditError("Sort out every problem before this box ships.")
    parcels = []
    for who in session.chosen:
        shared = next((home.split("+") for home in session.together if who in home.split("+")), [who])
        people = [each for each in session.chosen if each in shared]
        if people not in parcels:
            parcels.append(people)
    number = session.boxes[0]["number"]
    session.shipment = [number + at for at in range(1, len(parcels) + 1)]
    session.shipments += 1
    for at, people in enumerate(parcels, start=1):
        session.boxes.insert(0, {
            "number": number + at, "days": 0, "customers": people, "items": sorted(session.items),
            "status": "Label printed", "street": _street(session.customers[people[0]]), "ticket": session.ticket,
            "part": f"Box {at} of {len(parcels)}" if len(parcels) > 1 else "1 box"})
    session.empty()


EDITS = {"find": _find, "remove": _remove, "need": _pick_need, "tick": _tick, "ticket": _set_ticket, "fix": _fix,
         "skip": _skip, "undo": _undo, "ship": _ship}


def _apply(session, edit):
    if not isinstance(edit, dict):
        raise EditError(NOT_UNDERSTOOD)
    EDITS[_known(edit, "type", EDITS)](session, edit)
    # A choice about a problem lasts only while the box still has that problem.
    session.skipped &= {problem["id"] for problem in _all_problems(session)}
    session.together &= set(_homes(session))


def _shown_customer(session, who):
    customer = session.customers[who]
    past = [{"when": _when(box["days"]).capitalize(), "items": _names(box["items"]), "status": box["status"]}
            for box in _past(session, who)]
    return {"id": who, "name": customer["name"], "pet": customer["pet"], "kind": customer["kind"],
            "about": customer["about"], "address": f"{_street(customer)}, {store.TOWN.split(',')[0]}", "past": past}


def _shown_box(session, box):
    people = [session.customers[who] for who in box["customers"]]
    return {"tracking": f"ZE-{box['number']}", "sent": _when(box["days"]).capitalize(),
            "customer": " and ".join(each["name"] for each in people),
            "pets": [{"name": each["pet"], "kind": each["kind"]} for each in people],
            "items": _names(box["items"]), "ticket": box["ticket"], "street": box["street"], "town": store.TOWN,
            "part": box["part"], "new": box["number"] in session.shipment}


def view_after(edits):
    """Everything the page draws, after replaying `edits` on a fresh store."""
    if not isinstance(edits, list):
        raise EditError(NOT_UNDERSTOOD)
    session = Session()
    for edit in edits:
        _apply(session, edit)
    problems = _all_problems(session)
    still_open = [problem for problem in problems if problem["id"] not in session.skipped]
    return {
        "carrier": store.CARRIER,
        "names": [{"name": session.customers[who]["name"], "kind": session.customers[who]["kind"]}
                  for who in store.TRY],
        "needs": [{"id": key, "name": name} for key, name in store.NEEDS.items()],
        "groups": [{"name": group, "items": [{"id": key, "name": item["name"]} for key, item in store.ITEMS.items()
                                             if item["group"] == group]} for group in store.GROUPS],
        "customers": [_shown_customer(session, who) for who in session.chosen],
        "draft": {"need": session.need, "items": sorted(session.items), "ticket": session.ticket,
                  "together": [name for home in sorted(session.together) for name in _people(session, home)]},
        "problems": still_open,
        "settled": [{"id": problem["id"], "text": PROBLEMS[problem["kind"]][1]} for problem in problems
                    if problem["id"] in session.skipped],
        "ready": bool(session.chosen and session.items and not still_open),
        "boxes": [_shown_box(session, box) for box in session.boxes],
        "shipments": session.shipments,
    }
