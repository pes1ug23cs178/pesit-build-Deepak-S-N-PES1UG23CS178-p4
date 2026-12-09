import csv
import os

from flask import Flask, jsonify, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "p4_pincodes.csv")

app = Flask(__name__)


def load_pincodes(path):
    data = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            data[row["pincode"]] = row
    return data


PINCODES = load_pincodes(CSV_PATH)


@app.route("/serviceability")
def serviceability():
    pincode = request.args.get("pincode")
    cod_amount = request.args.get("cod_amount")

    row = PINCODES.get(pincode)
    if row is None:
        return jsonify({"pincode": pincode, "serviceable": False,
                        "cod_allowed": False, "reason": "Pincode not found"})

    serviceable = row["serviceable"] == "Y"
    cod_allowed = row["cod_allowed"] == "Y" and int(cod_amount) <= int(row["max_cod"])
    return jsonify({"pincode": pincode, "city": row["city"],
                    "serviceable": serviceable, "cod_allowed": cod_allowed})


if __name__ == "__main__":
    app.run(debug=True)
