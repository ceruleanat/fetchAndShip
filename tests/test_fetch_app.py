# fetch-and-ship/tests/test_fetch_app.py
import json

import pytest
from fastapi.testclient import TestClient

from conftest import expect
from fetch_app import MAX_BYTES, MAX_EDITS, app

client = TestClient(app)
MAYA = {"type": "find", "text": "Maya"}
DEVON = {"type": "find", "text": "Devon"}
HAY = {"type": "tick", "item": "timothy-hay", "on": True}
SHIP = {"type": "ship"}


def find(page, text):
    page.fill("#lookup", text)
    page.click("#find")


def slow_replies(page, milliseconds):
    page.evaluate("""(wait) => {
        const send = window.fetch;
        window.fetch = async (...args) => {
            const reply = await send(...args);
            await new Promise((done) => setTimeout(done, wait));
            return reply;
        };
    }""", milliseconds)


def test_lookup_finds_or_says_nobody(page):
    expect(page.locator("#lookup")).to_have_value("")
    expect(page.locator("#try button")).to_have_text(["Maya Ortiz", "Devon Park", "Priya Shah", "Sam Shah"])
    find(page, "Mya Ortez")
    expect(page.locator("#find-notice")).to_have_text("Nobody by that name yet.")
    expect(page.locator("#lookup")).to_have_value("Mya Ortez")
    expect(page.locator("#try")).to_be_visible()
    find(page, "ze-1045")
    expect(page.locator(".customer")).to_contain_text("Omar Reyes")
    expect(page.locator("#find-notice")).to_be_hidden()
    expect(page.locator("#try")).to_be_hidden()


def test_a_name_to_try_finds_its_customer(page):
    page.click("#try button:has-text('Devon')")
    expect(page.locator(".customer")).to_contain_text("Miso")
    find(page, "devon park")
    expect(page.locator("#find-notice")).to_have_text("Already on the list.")


def test_lookup_shows_pets_and_past_boxes(page):
    find(page, "Maya")
    row = page.locator(".customer")
    for text in ("Biscuit", "senior beagle, no chicken", "18 Willow Lane, Fernbrook", "2 days ago", "Joint chews"):
        expect(row).to_contain_text(text, ignore_case=True)
    find(page, "Shah")
    expect(page.locator(".customer")).to_have_count(3)
    page.click("#remove-maya")
    expect(page.locator(".customer .name")).to_have_text(["Priya Shah", "Sam Shah"])


@pytest.mark.parametrize("who, need, item, title, fix, left", [
    ("Maya", "treats", "chicken-jerky", "Biscuit can’t have chicken.", "Swap for peanut butter", ["rope-tug"]),
    ("Maya", "food", None, "A bag went out 2 days ago.", "Take it out", []),
    ("Devon", "food", None, "Which apartment?", "Save", ["tuna-wet-food"]),
    ("Shah", "treats", None, "These two share a home.", "Pack them together", ["peanut-butter-bites", "rope-tug"]),
])
def test_each_problem_is_named_and_fixed(page, pack, who, need, item, title, fix, left):
    pack(who, need=need)
    if item:
        page.click("#item-peanut-butter-bites")
        page.click(f"#item-{item}")
        left = [*left, "peanut-butter-bites"]
        expect(page.locator(f"#item-{item}")).to_have_class("flagged")
    expect(page.locator(".problem")).to_contain_text(title)
    expect(page.locator("#ship")).to_be_disabled()
    if who == "Devon":
        page.fill(".problem input", "4B")
    page.click(f".problem button:has-text('{fix}')")
    expect(page.locator(".problem")).to_have_count(0)
    ticked = page.locator("#items input:checked").evaluate_all("(all) => all.map((each) => each.value)")
    assert sorted(ticked) == sorted(left)


def test_the_packing_page_says_who_the_box_is_for(page, pack):
    pack("Maya")
    expect(page.locator("#who")).to_have_text(
        "1Maya OrtizBiscuit, senior beagle, no chicken18 Willow Lane, FernbrookChange")
    page.click("#change")
    pack("Shah")
    expect(page.locator("#who strong")).to_have_text("Maya Ortiz, Priya Shah and Sam Shah")


def test_two_problems_show_together(page, pack):
    pack("Maya", need="food")
    page.click("#item-chicken-jerky")
    expect(page.locator(".problem")).to_have_count(2)
    page.click(".problem >> nth=0 >> text=Send it as is")
    expect(page.locator(".problem")).to_have_count(1)
    expect(page.locator(".settled")).to_contain_text("The allergy: sending it as is.")
    expect(page.locator("#ship")).to_be_disabled()


def test_refresh_restores_the_starting_store(page, pack):
    pack("Maya", need="medicine")
    page.click("#ship")
    expect(page.locator("#sent")).to_contain_text("ZE-1048")
    page.reload()
    expect(page.locator("#try")).to_be_visible()
    find(page, "ZE-1048")
    expect(page.locator("#find-notice")).to_have_text("Nobody by that name yet.")


def test_visitors_do_not_share_boxes(page, pack, browser, site):
    pack("Maya", need="medicine")
    page.click("#ship")
    expect(page.locator("#sent")).to_contain_text("ZE-1048")
    other = browser.new_page()
    other.goto(site)
    find(other, "ZE-1048")
    expect(other.locator("#find-notice")).to_have_text("Nobody by that name yet.")
    other.close()


@pytest.mark.parametrize("body, status", [
    ("not json", 400), ("[" * 5000, 400), ("{}", 422), ('[{"type":"erase"}]', 422),
    (json.dumps([MAYA, SHIP]), 422),
    (json.dumps([DEVON, HAY, {"type": "fix", "problem": "apartment:devon", "value": " "}]), 422),
    (json.dumps([DEVON, HAY, {"type": "fix", "problem": "apartment:devon", "value": "4" * 9}]), 422),
    (json.dumps([{"type": "ticket", "value": "4" * 21}]), 422),
    (json.dumps([SHIP] * (MAX_EDITS + 1)), 413), (" " * (MAX_BYTES + 1), 413),
])
def test_bad_boxes_are_refused(body, status):
    response = client.post("/demo/render", content=body)
    assert response.status_code == status
    assert response.json()["error"], "the visitor gets a message, not a crash"


def test_a_blank_apartment_is_explained_and_can_be_retried(page, pack):
    pack("Devon", need="food")
    page.click(".problem button")
    expect(page.locator("#pack-notice")).to_contain_text("Type the apartment number, like 4B.")
    page.fill(".problem input", "4B")
    page.keyboard.press("Enter")
    expect(page.locator("#who")).to_contain_text("220 Harbor Street, Apt 4B")
    expect(page.locator("#pack-notice")).to_be_hidden()


def test_open_problems_block_shipping(page, pack):
    pack("Devon", need="food")
    expect(page.locator(".problem button")).to_have_text(["Save"])
    expect(page.locator("#ship")).to_be_disabled()
    for last, reason in ((SHIP, "every problem"), ({"type": "skip", "problem": "apartment:devon"}, "apartment")):
        reply = client.post("/demo/render", json=[DEVON, HAY, last])
        assert reply.status_code == 422 and reason in reply.json()["error"]


def test_a_ship_pressed_before_a_problem_arrives_does_not_ship(page, pack):
    pack("Maya", need="treats")
    expect(page.locator("#ship")).to_be_enabled()
    slow_replies(page, 200)
    page.click("#item-chicken-jerky")
    page.click("#ship")
    expect(page.locator(".problem")).to_contain_text("can’t have chicken")
    expect(page.locator("#sent")).to_be_hidden()


@pytest.mark.parametrize("press, sent", [
    ("Send two boxes", ["ZE-1048", "ZE-1049"]), ("Pack them together", ["ZE-1048"]),
])
def test_shipping_makes_the_right_boxes(page, pack, press, sent):
    pack("Shah", need="treats")
    page.click(f"text={press}")
    page.click("#ship")
    expect(page.locator("#label-title")).to_have_text("4It’s on its way!")
    expect(page.locator("#sent .tracking")).to_have_text(sent)
    page.click("#again")
    expect(page.locator("#try")).to_be_visible()
    expect(page.locator(".customer")).to_have_count(0)


def test_a_shipment_is_announced_once_with_its_boxes(page, pack):
    page.evaluate("""() => {
        window.heard = [];
        document.addEventListener('shipped', (event) => window.heard.push(event.detail.map((box) => box.tracking)));
    }""")
    pack("Maya", need="medicine")
    page.click("#ship")
    expect(page.locator("#sent")).to_be_visible()
    assert page.evaluate("window.heard") == [["ZE-1048"]]


@pytest.mark.parametrize("wait", [0, 300])
def test_a_double_press_ships_once(page, pack, wait):
    pack("Maya", need="medicine")
    expect(page.locator("#ship")).to_be_enabled()
    slow_replies(page, wait)
    page.dblclick("#ship")
    if wait:
        page.click("#ship")
    expect(page.locator("#sent .tracking")).to_have_text(["ZE-1048"])
    page.wait_for_timeout(wait * 2 + 100)
    expect(page.locator("#sent .tracking")).to_have_text(["ZE-1048"])
    page.click("#again")
    find(page, "Maya")
    expect(page.locator(".customer .past li")).to_have_count(3)


@pytest.mark.parametrize("who, press, stays", [
    ("Maya", "Send it as is", ".settled"), ("Shah", "Send two boxes", ".settled"),
    ("Shah", "Pack them together", "#who"),
])
def test_undo_brings_the_problem_back(page, pack, who, press, stays):
    pack(who, need="food" if who == "Maya" else "treats")
    page.click(f"text={press}")
    expect(page.locator("#ship")).to_be_enabled()
    page.click(f"{stays} >> text=Undo")
    expect(page.locator(".problem")).to_have_count(1)
    expect(page.locator("#ship")).to_be_disabled()


def test_no_answer_keeps_the_ticks(page, pack):
    pack("Maya", need="treats")
    page.route("**/demo/render", lambda route: route.abort())
    page.click("#item-chicken-jerky")
    expect(page.locator("#pack-notice")).to_contain_text("That didn’t go through. Try again.")
    for item in ("chicken-jerky", "peanut-butter-bites", "rope-tug"):
        expect(page.locator(f"#item-{item}")).to_be_checked()
    page.click("#ship")
    expect(page.locator("#pack-notice")).to_be_visible()
    page.unroute("**/demo/render")
    page.click("#ship")
    expect(page.locator(".problem")).to_contain_text("can’t have chicken")
    expect(page.locator("#item-rope-tug")).to_be_checked()


def test_an_unchecked_box_is_never_called_good(page, pack):
    pack("Maya")
    page.route("**/demo/render", lambda route: route.abort())
    page.click("#item-chicken-jerky")
    expect(page.locator("#pack-notice")).to_be_visible()
    page.click("#change")
    page.click("#next")
    expect(page.locator("#pack-notice")).to_contain_text("That didn’t go through. Try again.")
    expect(page.locator(".okay")).to_have_count(0)
    expect(page.locator("#say")).not_to_contain_text("Good to go!")


def keep_a_bad_ticket_offline(page):
    page.route("**/demo/render", lambda route: route.abort())
    for act in (lambda: page.click("#item-rope-tug"),
                lambda: page.fill("#ticket", "T\u200b204"),
                lambda: page.click("#item-ear-cleaner")):
        with page.expect_event("requestfailed"):
            act()
            page.locator("#ticket").blur()
    expect(page.locator("#pack-notice")).to_be_visible()
    page.unroute("**/demo/render")


def test_a_message_not_yet_shown_stops_the_box(page, pack):
    pack("Maya")
    keep_a_bad_ticket_offline(page)
    page.locator("#ship").hover()
    page.mouse.down()
    with page.expect_response(lambda reply: reply.ok):
        page.evaluate("document.getElementById('item-timothy-hay').click()")
    page.wait_for_timeout(200)
    page.mouse.up()
    expect(page.locator("#pack-notice")).to_contain_text("A ticket number is at most")
    expect(page.locator("#screen-pack")).to_be_visible()


def test_the_same_message_twice_stops_the_box_again(page, pack):
    pack("Maya")
    page.click("#item-rope-tug")
    page.fill("#ticket", "T\u200b1")
    page.locator("#ticket").blur()
    expect(page.locator("#pack-notice")).to_contain_text("A ticket number is at most")
    page.locator("#ship").hover()
    page.mouse.down()
    with page.expect_response("**/demo/render"):
        page.evaluate("""() => {
            const ticket = document.getElementById('ticket');
            ticket.value = 'T\u200b2';
            ticket.dispatchEvent(new Event('change'));
        }""")
    page.wait_for_timeout(200)
    page.mouse.up()
    page.wait_for_timeout(300)
    expect(page.locator("#screen-pack")).to_be_visible()
    expect(page.locator("#pack-notice")).to_contain_text("A ticket number is at most")


def test_a_message_that_arrives_during_a_press_shows_on_the_next_screen(page):
    find(page, "Maya")
    expect(page.locator(".customer")).to_have_count(1)
    page.locator("#next").hover()
    page.mouse.down()
    with page.expect_response("**/demo/render"):
        page.evaluate("""() => {
            document.getElementById('lookup').value = 'Devn';
            document.getElementById('lookup-form').requestSubmit();
        }""")
    page.wait_for_timeout(200)
    page.mouse.up()
    expect(page.locator("#pack-notice")).to_contain_text("Nobody by that name yet.")
    page.locator("#ticket").fill("T\u200b1")
    page.locator("#change").hover()
    page.mouse.down()
    with page.expect_response("**/demo/render"):
        page.evaluate("document.getElementById('ticket').dispatchEvent(new Event('change'))")
    page.wait_for_timeout(200)
    page.mouse.up()
    expect(page.locator("#find-notice")).to_contain_text("A ticket number is at most")


def test_a_kept_change_the_server_refuses_is_dropped_alone(page, pack):
    pack("Maya")
    keep_a_bad_ticket_offline(page)
    page.click("#ship")
    expect(page.locator("#pack-notice")).to_contain_text("A ticket number is at most")
    expect(page.locator("#pack-notice")).to_be_visible()
    for item in ("rope-tug", "ear-cleaner"):
        expect(page.locator(f"#item-{item}")).to_be_checked()
    page.fill("#ticket", "T 204")
    page.keyboard.press("Enter")
    expect(page.locator("#pack-notice")).to_be_hidden()
    page.click("#ship")
    expect(page.locator("#sent .tracking")).to_have_text(["ZE-1048"])


def test_a_name_added_while_a_removal_is_pending_is_not_called_a_repeat(page):
    find(page, "Maya")
    expect(page.locator(".customer")).to_have_count(1)
    slow_replies(page, 300)
    page.click("#remove-maya")
    find(page, "Devon")
    expect(page.locator(".customer .name")).to_have_text(["Devon Park"])
    expect(page.locator("#find-notice")).to_be_hidden()


def test_no_answer_keeps_the_name_typed(page):
    page.route("**/demo/render", lambda route: route.abort())
    find(page, "Maya Ortiz")
    expect(page.locator("#find-notice")).to_have_text("That didn’t go through. Try again.")
    expect(page.locator("#lookup")).to_have_value("Maya Ortiz")
    page.unroute("**/demo/render")
    page.click("#find")
    expect(page.locator(".customer")).to_have_count(1)


def test_quick_ticks_all_count_and_a_typed_ticket_ships(page, pack):
    pack("Maya")
    slow_replies(page, 150)
    for item in ("rope-tug", "squeaky-hedgehog", "ear-cleaner"):
        page.click(f"#item-{item}")
    expect(page.locator("#ship")).to_be_enabled()
    for item in ("rope-tug", "squeaky-hedgehog", "ear-cleaner"):
        expect(page.locator(f"#item-{item}")).to_be_checked()
    page.fill("#ticket", "T 204")
    with page.expect_request(lambda request: '"ship"' in (request.post_data or "")) as sent:
        page.click("#ship", delay=100)
    assert '"T 204"' in sent.value.post_data
    expect(page.locator("#sent")).to_be_visible()


def test_phone_width_has_no_sideways_scroll(page, pack, sideways):
    assert sideways() == 0, "the first page scrolls sideways"
    find(page, "Shah")
    expect(page.locator(".customer")).to_have_count(2)
    assert sideways() == 0, "the list of customers scrolls sideways"
    pack("Devon", "Maya", need="food")
    page.click("#item-chicken-jerky")
    expect(page.locator(".problem")).to_have_count(3)
    assert sideways() == 0, "the packing page scrolls sideways"
    page.click("text=Send two boxes")
    page.click("text=Send it as is")
    page.fill(".problem input", "4B")
    page.click(".problem button")
    expect(page.locator(".settled")).to_have_count(2)
    assert sideways() == 0, "the settled problems scroll sideways"
    page.click("#ship")
    expect(page.locator("#sent li")).to_have_count(4)
    assert sideways() == 0, "the shipped page scrolls sideways"


def test_pages_are_not_cached():
    assert client.get("/").headers["cache-control"] == "no-store"
