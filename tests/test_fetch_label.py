# fetch-and-ship/tests/test_fetch_label.py
import re

import pytest

from conftest import expect

WATCH = """() => {
    window.slides = [];
    document.addEventListener('shipped', () => { window.shippedAt = performance.now(); });
    for (const kind of ['animationstart', 'animationend']) {
        document.addEventListener(kind, () => window.slides.push([kind, performance.now() - window.shippedAt]));
    }
}"""


def ship(page):
    page.click("#ship")
    expect(page.locator("#screen-label")).to_be_visible()


def pdf_pages(page):
    """The size in points of every page the browser prints."""
    found = re.findall(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", page.pdf(prefer_css_page_size=True))
    return [(round(float(wide)), round(float(tall))) for wide, tall in found]


def test_label_slides_for_450_ms(page, pack):
    page.evaluate(WATCH)
    pack("Maya", need="medicine")
    ship(page)
    page.wait_for_function("window.slides.length === 2")
    (_, started), (_, ended) = page.evaluate("window.slides")
    assert started < 100, "the slide starts as the box ships"
    assert 430 <= ended - started <= 520, "the slide lasts 450 ms, give or take a frame or two"
    expect(page.locator(".sliding")).to_have_count(0)


def test_reduced_motion_has_no_slide(page, pack):
    page.emulate_media(reduced_motion="reduce")
    page.evaluate(WATCH)
    pack("Maya", need="medicine")
    ship(page)
    expect(page.locator(".label")).to_be_in_viewport()
    assert page.evaluate("document.getAnimations().length + window.slides.length") == 0
    slot, label = page.locator(".slot").bounding_box(), page.locator(".label").bounding_box()
    assert label["y"] + 10 >= slot["y"] + slot["height"], "the label is already out of the printer"


def test_only_the_label_prints(page, pack):
    pack("Maya", need="medicine")
    ship(page)
    page.evaluate("() => { window.print = () => { window.printed = (window.printed || 0) + 1; }; }")
    page.click("#print")
    assert page.evaluate("window.printed") == 1
    page.emulate_media(media="print")
    for hidden in (".bar", ".note", "#label-title", ".slot", "#print", "#again"):
        expect(page.locator(hidden)).to_be_hidden()
    expect(page.locator(".label")).to_be_visible()
    assert pdf_pages(page) == [(288, 432)], "one page, 4 by 6 inches at 72 points an inch"


def test_label_says_demo_and_shows_the_apartment(page, pack):
    pack("Devon", need="food")
    page.fill(".problem input", "4B")
    page.keyboard.press("Enter")
    expect(page.locator("#ship")).to_be_enabled()
    ship(page)
    label = page.locator(".label")
    for text in ("Zoomies Express", "Devon Park", "220 Harbor Street, Apt 4B", "Fernbrook, OR 00000",
                 "1 box · Tuna wet food, 12 cans", "ZE-1048", "Demo: not valid for shipping"):
        expect(label).to_contain_text(text)


@pytest.mark.parametrize("names, count, button", [
    (["Maya"], 1, "Print or save as PDF"), (["Shah"], 2, "Print both labels"),
    (["Shah", "Maya"], 3, "Print all labels"),
])
def test_two_boxes_show_and_print_both_labels(page, pack, names, count, button):
    pack(*names, need="treats")
    if count > 1:
        page.click("text=Send two boxes")
    expect(page.locator("#ship")).to_be_enabled()
    ship(page)
    expect(page.locator(".label")).to_have_count(count)
    expect(page.locator("#print")).to_have_text(button)
    expect(page.locator(".label .contents").first).to_contain_text("1 box" if count == 1 else f"Box 1 of {count}")
    tops = page.locator(".paper").evaluate_all("(all) => all.map((each) => each.getBoundingClientRect().top)")
    assert len(set(tops)) == (count + 1) // 2, "labels sit two to a row"
    assert pdf_pages(page) == [(288, 432)] * count


def test_labels_fit_a_phone(page, pack, sideways):
    pack("Shah", need="treats")
    page.click("text=Send two boxes")
    ship(page)
    assert sideways() == 0
    first, second = (page.locator(".paper").nth(at).bounding_box() for at in (0, 1))
    assert second["y"] >= first["y"] + first["height"], "the second label is under the first"


@pytest.mark.parametrize("media", ["screen", "print"])
def test_a_full_box_fits_its_label(page, pack, media):
    pack("Shah")
    for item in page.locator("#items input").all():
        item.check()
    page.click("text=Pack them together")
    page.locator("#undo-together").wait_for()
    problems = page.locator(".problem")
    for left in range(problems.count() - 1, -1, -1):
        problems.locator(".link").first.click()
        expect(problems).to_have_count(left)
    ship(page)
    page.emulate_media(media=media)
    over = page.locator(".label").evaluate("(each) => each.scrollHeight - each.clientHeight")
    assert over <= 0, f"the label's contents run over by {over}px"
