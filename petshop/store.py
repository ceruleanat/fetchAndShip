# fetch-and-ship/petshop/store.py
"""The made-up pet store: its customers, their pets, what it sells and the boxes it has sent."""
import copy

TOWN = "Fernbrook, OR 00000"
CARRIER = "Zoomies Express"
GROUPS = ("Food", "Treats", "Toys", "Medicine")

# `short` names the item on a swap button, `noun` in a sentence, and `pack` is what one of a food is called.
ITEMS = {
    "salmon-kibble": {"name": "Salmon kibble, 30 lb", "group": "Food", "short": "salmon kibble", "noun": "kibble",
                      "pack": "bag", "has": ("fish",)},
    "chicken-kibble": {"name": "Chicken kibble, 30 lb", "group": "Food", "short": "chicken kibble",
                       "noun": "kibble", "pack": "bag", "has": ("chicken",)},
    "tuna-wet-food": {"name": "Tuna wet food, 12 cans", "group": "Food", "short": "tuna", "noun": "wet food",
                      "pack": "case", "has": ("fish",)},
    "timothy-hay": {"name": "Timothy hay, 5 lb", "group": "Food", "short": "hay", "noun": "hay", "pack": "bag",
                    "has": ()},
    "chicken-jerky": {"name": "Chicken jerky", "group": "Treats", "short": "jerky", "noun": "jerky",
                      "has": ("chicken",)},
    "peanut-butter-bites": {"name": "Peanut butter bites", "group": "Treats", "short": "peanut butter",
                            "noun": "treat", "has": ()},
    "catnip-crunchies": {"name": "Catnip crunchies", "group": "Treats", "short": "catnip", "noun": "treat",
                         "has": ()},
    "rope-tug": {"name": "Rope tug", "group": "Toys", "has": ()},
    "squeaky-hedgehog": {"name": "Squeaky hedgehog", "group": "Toys", "has": ()},
    "feather-wand": {"name": "Feather wand", "group": "Toys", "has": ()},
    "flea-drops": {"name": "Flea drops", "group": "Medicine", "has": ()},
    "joint-chews": {"name": "Joint chews", "group": "Medicine", "has": ()},
    "ear-cleaner": {"name": "Ear cleaner", "group": "Medicine", "has": ()},
}

NEEDS = {
    "food": "Food refill",
    "kit": "New pet kit",
    "treats": "Treats and toys",
    "medicine": "Medicine",
    "replacement": "Replacement",
}
TREATS_AND_TOYS = ("peanut-butter-bites", "rope-tug")
# The treat and toy in a new pet kit; its food is the pet's usual one.
KITS = {
    "dog": TREATS_AND_TOYS,
    "dane": TREATS_AND_TOYS,
    "cat": ("catnip-crunchies", "feather-wand"),
    "rabbit": ("catnip-crunchies", "rope-tug"),
}

_CUSTOMERS = {
    "maya": {"name": "Maya Ortiz", "pet": "Biscuit", "kind": "dog", "about": "senior beagle, no chicken",
             "allergy": "chicken", "street": "18 Willow Lane", "food": "salmon-kibble", "medicine": "joint-chews"},
    "devon": {"name": "Devon Park", "pet": "Miso", "kind": "cat", "about": "tabby cat",
              "street": "220 Harbor Street", "building": True, "food": "tuna-wet-food", "medicine": "flea-drops"},
    "priya": {"name": "Priya Shah", "pet": "Clover", "kind": "rabbit", "about": "lop rabbit",
              "street": "7 Orchard Road", "food": "timothy-hay", "medicine": "ear-cleaner"},
    "sam": {"name": "Sam Shah", "pet": "Moose", "kind": "dane", "about": "Great Dane puppy",
            "street": "7 Orchard Road", "food": "chicken-kibble", "medicine": "flea-drops"},
    "lena": {"name": "Lena Fox", "pet": "Pickles", "kind": "cat", "about": "calico cat",
             "street": "31 Juniper Court", "food": "tuna-wet-food", "medicine": "ear-cleaner"},
    "omar": {"name": "Omar Reyes", "pet": "Tank", "kind": "dane", "about": "gentle Great Dane",
             "street": "5 Mill Pond Way", "food": "chicken-kibble", "medicine": "joint-chews"},
}
# The names offered to a visitor who has nobody in mind.
TRY = ("maya", "devon", "priya", "sam")

# Newest first: (tracking, days ago, customer, items, status).
_BOXES = (
    (1047, 1, "lena", ("catnip-crunchies", "feather-wand"), "Picked up"),
    (1046, 2, "maya", ("salmon-kibble",), "On its way"),
    (1045, 4, "omar", ("chicken-kibble",), "Delivered"),
    (1044, 6, "devon", ("flea-drops",), "Delivered"),
    (1043, 21, "priya", ("timothy-hay",), "Delivered"),
    (1042, 35, "maya", ("joint-chews", "rope-tug"), "Delivered"),
    (1041, 61, "sam", ("rope-tug", "peanut-butter-bites"), "Delivered"),
)
# Devon moved after this box, so its label keeps the address it was sent to.
_EARLIER_STREETS = {1044: "9 Pear Tree Lane"}


def new_store():
    """A fresh copy of the customers and the boxes already sent, newest first."""
    customers = copy.deepcopy(_CUSTOMERS)
    boxes = [{"number": number, "days": days, "customers": [who], "items": list(items), "status": status,
              "street": _EARLIER_STREETS.get(number, customers[who]["street"]), "ticket": "", "part": "1 box"}
             for number, days, who, items, status in _BOXES]
    return customers, boxes
