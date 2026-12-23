# fetch-and-ship/tests/test_fetch_sheet.py
import csv
from pathlib import Path

import pytest

from conftest import expect

COLUMNS = ["Sent", "Customer", "Pet", "In the box", "Tracking"]


def ship(page, pack, *names, need="medicine", ticket=""):
    pack(*names, need=need)
    if ticket:
        page.fill("#ticket", ticket)
    if names == ("Shah",):
        page.click("text=Send two boxes")
    page.click("#ship")
    expect(page.locator("#screen-label")).to_be_visible()


def rows(page):
    return page.locator("#rows tr").evaluate_all(
        "(all) => all.map((row) => [...row.cells].slice(0, 5).map((cell) => cell.textContent))")


def downloaded(page):
    with page.expect_download() as started:
        page.click("#download")
    assert started.value.suggested_filename == "fetch-and-ship-boxes.csv"
    with Path(started.value.path()).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.reader(file))


def test_new_row_is_on_top_and_tinted(page, pack):
    page.click("#tab-sheet")
    expect(page.locator("#rows tr")).to_have_count(7)
    expect(page.locator("#rows .new")).to_have_count(0)
    page.click("#tab-pack")
    ship(page, pack, "Maya")
    page.click("#tab-sheet")
    assert rows(page)[0] == ["Today", "Maya Ortiz", "Biscuit", "Joint chews", "ZE-1048"]
    expect(page.locator("#rows .new")).to_have_count(1)
    page.click("#tab-pack")
    ship(page, pack, "Shah", need="treats")
    page.click("#tab-sheet")
    assert [row[4] for row in rows(page)][:4] == ["ZE-1050", "ZE-1049", "ZE-1048", "ZE-1047"]
    expect(page.locator("#rows .new .cell-tracking")).to_have_text(["ZE-1050", "ZE-1049"])


@pytest.mark.parametrize("ticket", ['Rush, "today"', "T 204"])
def test_csv_round_trips(page, pack, ticket):
    ship(page, pack, "Maya", ticket=ticket)
    page.click("#tab-sheet")
    head, *lines = downloaded(page)
    assert head == [*COLUMNS, "Ticket number"]
    assert [line[:5] for line in lines] == rows(page)
    assert [line[5] for line in lines] == [ticket] + [""] * 7


@pytest.mark.parametrize("ticket", ["=1+1", "+1", "-1", "@now"])
def test_csv_cells_are_never_formulas(page, pack, ticket):
    ship(page, pack, "Maya", ticket=ticket)
    page.click("#tab-sheet")
    assert downloaded(page)[1][5] == f"'{ticket}"


def test_see_label_opens_that_label(page, pack):
    ship(page, pack, "Maya")
    for tracking, title, address in (("ZE-1044", "Sent 6 days ago", "9 Pear Tree Lane"),
                                     ("ZE-1048", "Sent today", "18 Willow Lane")):
        page.click("#tab-sheet")
        page.click(f"#see-{tracking}")
        expect(page.locator("#label-text")).to_have_text(title)
        expect(page.locator("#label-number")).to_be_hidden()
        expect(page.locator(".label")).to_have_count(1)
        expect(page.locator(".label")).to_contain_text(address)
        expect(page.locator(".label")).to_contain_text(tracking)
        expect(page.locator("#tab-sheet")).to_have_attribute("aria-current", "page")
        expect(page.locator("#again")).to_be_hidden()
        page.click("#back")
        expect(page.locator("#screen-sheet")).to_be_visible()
        expect(page.locator(f"#see-{tracking}")).to_be_focused()


def test_shipping_after_an_old_label_has_its_own_title(page, pack):
    page.click("#tab-sheet")
    page.click("#see-ZE-1043")
    page.click("#tab-pack")
    ship(page, pack, "Maya")
    expect(page.locator("#label-title")).to_have_text("4It’s on its way!")
    expect(page.locator("#again")).to_be_visible()
    expect(page.locator("#back")).to_be_hidden()


def test_the_box_being_packed_waits_while_the_sheet_is_open(page, pack):
    pack("Maya", need="medicine")
    page.click("#tab-sheet")
    page.click("#tab-pack")
    expect(page.locator("#item-joint-chews")).to_be_checked()
    expect(page.locator("#screen-pack")).to_be_visible()


def test_a_refusal_that_lands_while_the_sheet_is_open_waits_on_the_packing_page(page, pack):
    pack("Maya", need="medicine")
    page.fill("#ticket", "T\u200b1")
    with page.expect_response("**/demo/render"):
        page.click("#tab-sheet")
    page.wait_for_timeout(200)
    page.click("#tab-pack")
    expect(page.locator("#pack-notice")).to_contain_text("A ticket number is at most")


def test_sheet_fits_a_phone(page, pack, sideways):
    ship(page, pack, "Shah", need="treats")
    page.click("#tab-sheet")
    assert sideways() == 0
    first, second = (page.locator("#rows tr").nth(at).bounding_box() for at in (0, 1))
    assert first["height"] > 80 and second["y"] >= first["y"] + first["height"], "each row is a card"
    expect(page.locator("thead")).not_to_be_in_viewport()
