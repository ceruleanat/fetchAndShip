# fetch-and-ship/tests/test_fetch_engine.py
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from petshop.engine import EditError, view_after  # noqa: E402

SHIP = {"type": "ship"}


def find(text):
    return {"type": "find", "text": text}


def need(name):
    return {"type": "need", "need": name}


def tick(item, on=True):
    return {"type": "tick", "item": item, "on": on}


def problems(edits):
    return [problem["id"] for problem in view_after(edits)["problems"]]


def ticked(edits):
    return sorted(view_after(edits)["draft"]["items"])


TWO = [find("Maya"), tick("salmon-kibble"), tick("chicken-jerky")]
ALLERGY, REPEAT = "allergy:maya:chicken-jerky", "repeat:maya:salmon-kibble"


def test_two_problems_are_both_returned():
    found = view_after(TWO)["problems"]
    assert [p["id"] for p in found] == [ALLERGY, REPEAT], "the allergy is the more serious, so it comes first"
    assert [p["who"] for p in found] == ["Biscuit", "Biscuit"]
    assert found[0]["title"] == "Biscuit can’t have chicken."
    assert found[0]["fix"] == "Swap for peanut butter"
    assert found[1]["title"] == "A bag went out 2 days ago."
    assert found[1]["fix"] == "Take it out"
    assert all(p["skip"] for p in found)


def test_the_four_kinds_come_in_one_order():
    edits = [find("Maya"), find("Devon"), find("Shah"), tick("salmon-kibble"), tick("chicken-jerky")]
    assert [each.split(":")[0] for each in problems(edits)] == ["allergy", "repeat", "apartment", "home"]


@pytest.mark.parametrize("answer", ["fix", "skip"])
def test_fixing_one_problem_leaves_the_other(answer):
    assert problems(TWO + [{"type": answer, "problem": ALLERGY}]) == [REPEAT]
    assert problems(TWO + [{"type": answer, "problem": REPEAT}]) == [ALLERGY]


def test_a_swap_changes_the_items_and_a_skip_does_not():
    assert ticked(TWO + [{"type": "fix", "problem": ALLERGY}]) == ["peanut-butter-bites", "salmon-kibble"]
    assert ticked(TWO + [{"type": "skip", "problem": ALLERGY}]) == ["chicken-jerky", "salmon-kibble"]


def test_an_allergy_with_its_swap_already_packed_is_taken_out():
    edits = [find("Maya"), tick("peanut-butter-bites"), tick("chicken-jerky")]
    assert view_after(edits)["problems"][0]["fix"] == "Take it out"
    assert ticked(edits + [{"type": "fix", "problem": ALLERGY}]) == ["peanut-butter-bites"]


def test_a_shared_home_packs_one_box_until_undone():
    both = [find("Shah"), tick("rope-tug"), {"type": "fix", "problem": "home:priya+sam"}]
    boxes = view_after(both + [SHIP])["boxes"]
    assert [box["tracking"] for box in boxes[:2]] == ["ZE-1048", "ZE-1047"]
    assert boxes[0]["customer"] == "Priya Shah and Sam Shah" and boxes[0]["new"] and not boxes[1]["new"]
    assert boxes[1]["items"] == "Catnip crunchies, feather wand", "several items read as one phrase"
    apart = both + [{"type": "undo", "problem": "together"}]
    assert problems(apart) == ["home:priya+sam"]
    boxes = view_after(apart + [{"type": "skip", "problem": "home:priya+sam"}, SHIP])["boxes"]
    assert [(box["customer"], box["part"]) for box in boxes[:2]] == [
        ("Sam Shah", "Box 2 of 2"), ("Priya Shah", "Box 1 of 2")]


@pytest.mark.parametrize("edits", [
    None, {}, ["ship"], [{}], [{"type": []}], [{"type": "find", "text": 4}], [find("Nobody")], [find(" ")],
    [need("food")], [SHIP], TWO + [SHIP], [tick("salmon-kibble", "yes")], [tick(["rope-tug"])],
    [{"type": "undo", "problem": {}}], [{"type": "fix", "problem": ALLERGY}], [{"type": "ticket", "value": "x" * 21}],
    [{"type": "remove", "customer": "maya"}],
])
def test_an_edit_that_makes_no_sense_is_refused(edits):
    with pytest.raises(EditError):
        view_after(edits)


def test_undo_brings_a_skipped_problem_back():
    skipped = TWO + [{"type": "skip", "problem": ALLERGY}]
    assert [each["id"] for each in view_after(skipped)["settled"]] == [ALLERGY]
    assert problems(skipped + [{"type": "undo", "problem": ALLERGY}]) == [ALLERGY, REPEAT]


def test_a_skip_ends_when_its_item_is_taken_out():
    edits = TWO + [{"type": "skip", "problem": ALLERGY}, tick("chicken-jerky", False), tick("chicken-jerky")]
    assert ALLERGY in problems(edits), "a new tick is a new choice, so the allergy is named again"


def test_same_food_twice_in_a_session():
    first = [find("Sam"), tick("chicken-kibble"), SHIP]
    again = first + [find("Sam"), tick("chicken-kibble")]
    assert problems(first[:2]) == []
    assert problems(again) == ["repeat:sam:chicken-kibble"]
    assert view_after(again)["problems"][0]["title"] == "A bag went out today."


def test_food_older_than_a_week_is_not_a_repeat():
    assert problems([find("Priya"), tick("timothy-hay")]) == []


def test_shared_home_needs_both_chosen():
    assert problems([find("Priya"), tick("rope-tug")]) == []
    assert problems([find("Shah"), tick("rope-tug")]) == ["home:priya+sam"]
    assert problems([find("Shah"), tick("rope-tug"), {"type": "remove", "customer": "sam"}]) == []


def test_an_apartment_is_needed_and_stays_saved():
    edits = [find("Devon"), tick("tuna-wet-food")]
    found = view_after(edits)["problems"]
    assert [p["id"] for p in found] == ["apartment:devon"] and not found[0]["skip"]
    with pytest.raises(EditError):
        view_after(edits + [{"type": "skip", "problem": "apartment:devon"}])
    saved = edits + [{"type": "fix", "problem": "apartment:devon", "value": " 4B "}]
    assert problems(saved) == []
    assert view_after(saved + [SHIP])["boxes"][0]["street"] == "220 Harbor Street, Apt 4B"
    assert problems(saved + [SHIP, find("Devon"), tick("flea-drops")]) == []


def test_a_box_with_no_problem_is_ready():
    view = view_after([find("Maya"), need("medicine")])
    assert view["ready"] and view["problems"] == [] and view["settled"] == []
    assert not view_after([find("Maya")])["ready"], "an empty box is never ready"


@pytest.mark.parametrize("who, name, items", [
    ("Maya", "food", ["salmon-kibble"]), ("Priya", "food", ["timothy-hay"]),
    ("Maya", "medicine", ["joint-chews"]), ("Devon", "medicine", ["flea-drops"]),
    ("Maya", "treats", ["peanut-butter-bites", "rope-tug"]),
    ("Devon", "kit", ["catnip-crunchies", "feather-wand", "tuna-wet-food"]),
    ("Maya", "replacement", ["salmon-kibble"]), ("Shah", "food", ["timothy-hay"]),
    ("Sam", "replacement", ["peanut-butter-bites", "rope-tug"]),
])
def test_each_button_ticks_its_items(who, name, items):
    assert ticked([find(who), tick("ear-cleaner"), need(name)]) == items


def test_a_replacement_skips_the_same_food_check():
    assert problems([find("Maya"), need("food")]) == [REPEAT]
    assert problems([find("Maya"), need("replacement")]) == []


def test_the_button_stays_lit_after_a_tick_changes():
    view = view_after([find("Maya"), need("treats"), tick("chicken-jerky")])
    assert view["draft"]["need"] == "treats"


def test_starting_boxes_are_newest_first_and_every_customer_has_one():
    view = view_after([])
    assert [box["tracking"] for box in view["boxes"]] == [f"ZE-{n}" for n in range(1047, 1040, -1)]
    for name in view["names"]:
        assert view_after([find(name["name"])])["customers"][0]["past"], f"{name['name']} has no past box"
