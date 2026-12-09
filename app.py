import csv
import math
import os

from flask import Flask, jsonify, request

# Load the CSV relative to this file, never from a fixed laptop path.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "p4_pincodes.csv")

app = Flask(__name__)


def parse_row(row):
    """Turn one CSV row into clean typed values."""
    max_cod_raw = (row.get("max_cod") or "").strip()
    # Assumption: an empty max_cod means we don't know the limit, so COD is not allowed.
    max_cod = int(max_cod_raw) if max_cod_raw.isdigit() else 0
    return {
        "pincode": row["pincode"].strip(),
        "city": row["city"].strip(),
        "serviceable": row["serviceable"].strip().upper() == "Y",
        "cod_allowed": row["cod_allowed"].strip().upper() == "Y" and max_cod > 0,
        "max_cod": max_cod,
    }


def stricter(a, b):
    """For duplicate pincodes, keep the most restrictive combination."""
    return {
        "pincode": a["pincode"],
        "city": a["city"],
        "serviceable": a["serviceable"] and b["serviceable"],
        "cod_allowed": a["cod_allowed"] and b["cod_allowed"],
        "max_cod": min(a["max_cod"], b["max_cod"]),
    }


def load_pincodes(path):
    data = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rec = parse_row(row)
            pin = rec["pincode"]
            if pin in data:
                print(f"WARNING: duplicate pincode {pin} in CSV, using the stricter values")
                data[pin] = stricter(data[pin], rec)
            else:
                data[pin] = rec
    return data


PINCODES = load_pincodes(CSV_PATH)


def bad_request(message):
    return jsonify({"error": message}), 400


@app.route("/")
def index():
    return jsonify({"usage": "/serviceability?pincode=560020&cod_amount=1200"})


@app.route("/serviceability")
def serviceability():
    pincode = (request.args.get("pincode") or "").strip()
    cod_raw = (request.args.get("cod_amount") or "").strip()

    if not pincode:
        return bad_request("pincode is required")
    if not (pincode.isdigit() and len(pincode) == 6):
        return bad_request("pincode must be exactly 6 digits")

    # Assumption: no cod_amount means a prepaid order, so we only check serviceability.
    cod_amount = None
    if cod_raw:
        try:
            cod_amount = float(cod_raw)
        except ValueError:
            return bad_request("cod_amount must be a number")
        # float() accepts "nan" and "inf"; nan compares False to everything,
        # so without this check it would slip past the limit and get COD approved.
        if not math.isfinite(cod_amount):
            return bad_request("cod_amount must be a finite number")
        if cod_amount < 0:
            return bad_request("cod_amount cannot be negative")

    result = {"pincode": pincode, "cod_amount": cod_amount,
              "serviceable": False, "cod_allowed": False, "reason": None}

    rec = PINCODES.get(pincode)
    if rec is None:
        result["reason"] = "Pincode is not in our delivery network"
        return jsonify(result)

    result["city"] = rec["city"]
    result["max_cod"] = rec["max_cod"]

    if not rec["serviceable"]:
        result["reason"] = "We do not deliver to this pincode"
        return jsonify(result)

    result["serviceable"] = True

    if cod_amount is None:
        result["cod_allowed"] = None
        result["reason"] = "No cod_amount given, treated as a prepaid order"
    elif not rec["cod_allowed"]:
        result["reason"] = "Cash on delivery is not available for this pincode"
    elif cod_amount > rec["max_cod"]:
        result["reason"] = (f"COD amount {cod_amount:g} exceeds the limit of "
                            f"{rec['max_cod']} for this pincode")
    else:
        result["cod_allowed"] = True

    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
