# Fetch & Ship

A made-up pet store packs boxes for its customers. In this demo you look up a customer, tick what their pet needs,
fix the problems the demo catches and print the shipping label.

Every customer, pet, address and tracking number is made up. The carrier is too, so the labels can't ship anything.

## Where the idea came from

It's inspired by a shipping web app I created for work. I built Fetch & Ship from scratch with made up data so I can
share it.

| | The app for work | Fetch & Ship |
|---|---|---|
| **Ships** | Devices | Pet food, treats, toys and medicine, for a made-up store |
| **Built with** | Python and Flask | Python, FastAPI and JavaScript |
| **Who uses it** | Separate portals for different roles | One screen for everyone, with no login |
| **What it checks** | Addresses and device types | Allergies, repeat orders, addresses and shared homes |

## Try it

- Find **Maya Ortiz**, choose **Food refill** and tick **Chicken jerky**. Two problems come up.
- Find **Shah**, choose **Treats and toys**, then **Pack them together**.
- Open **Shipping sheet** to see every box, open an old label or download the sheet as a CSV file.
- Refresh the page to start over.

## Run it on your computer

You need Python 3.13. From this folder, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn fetch_app:app --port 8000
```

Then open http://127.0.0.1:8000. Press Ctrl+C to stop it.

On a Mac or Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`.

## Run the tests

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m pytest tests
```

## How it works

- `petshop/store.py` holds the made-up store.
- `petshop/engine.py` packs a box, finds its problems and ships it.
- `fetch_app.py` serves the page and one address, `POST /demo/render`.
- `static/app.js` keeps the visitor's changes in the browser tab, `static/label.js` draws the labels and
  `static/sheet.js` the shipping sheet.

The server saves nothing. The page sends its list of changes each time, and the server replays them on a fresh
copy of the store. That is why visitors never see each other's boxes, and why a refresh starts over.
