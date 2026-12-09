# P4 – Pincode serviceability API

## How to run

```
pip install -r requirements.txt && python app.py
```

Then open: **http://127.0.0.1:5000/serviceability?pincode=560020&cod_amount=1200**

Other URLs to try:
- Over the COD limit: http://127.0.0.1:5000/serviceability?pincode=560020&cod_amount=6000
- Pincode not in the CSV: http://127.0.0.1:5000/serviceability?pincode=560034&cod_amount=1200
- Not serviceable: http://127.0.0.1:5000/serviceability?pincode=560056&cod_amount=100

Run the tests with `python -m pytest -q`.

## Assumptions I made

1. **A pincode not in the CSV is not serviceable.** The example pincode in the problem (560034) is not in the data, so it returns `serviceable: false` with the reason "not in our delivery network".
2. **Duplicate pincodes use the stricter values.** 411001 appears twice with conflicting rows (COD Y with ₹10000, then COD N with ₹0). Wrongly allowing cash is the costlier mistake, so the API keeps the most restrictive combination (COD not allowed) and logs a warning when it loads.
3. **An empty `max_cod` means COD is not allowed.** For 411045 we do not know the limit, so we do not approve cash.
4. **If we don't deliver, COD is false**, even when the CSV says `cod_allowed=Y` (560023 and 560999).
5. **The COD limit is inclusive.** `cod_amount == max_cod` is allowed.
6. **No `cod_amount` means a prepaid order.** We only check serviceability and return `cod_allowed: null`.
7. **Bad input returns HTTP 400** with an error message: a missing pincode, a pincode that is not 6 digits, or a `cod_amount` that is non-numeric, negative, `nan` or `inf`. An unknown but well-formed pincode is a valid question, so it gets HTTP 200 with `serviceable: false`.
8. The CSV loads from the repo folder, with its path built relative to `app.py`.

## One thing the AI got wrong and how I caught it

The first version, the kind an AI writes on the first try (commit 1), loaded the CSV into a dict and returned `serviceable` and `cod_allowed` as two independent flags. It ran without errors, but when I probed it with edge-case pincodes:
- **560023 returned `serviceable: false` and `cod_allowed: true`.** That's a contradictory answer, because COD can't be allowed where we don't deliver.
- **The duplicate 411001 was silently overwritten.** `data[pincode] = row` kept only the last row and gave no warning, so the result depended on row order in the CSV.
- **There was no `reason` field**, even though the spec asks for one.

I caught these by calling the endpoint with every odd row in the CSV, not just the happy-path example. I fixed them by checking serviceability first, merging duplicates with "stricter wins", and adding a reason for every "no".

## One bug I hit and how I fixed it

**`cod_amount=nan` got COD approved.** I parsed the amount with `float()`, which accepts the strings `"nan"` and `"inf"`. NaN compares `False` against everything, so both `nan < 0` and `nan > max_cod` were false, and the request passed every check with `cod_allowed: true`. The JSON response was also invalid, because it contained a bare `NaN`. A test I wrote for strange inputs caught it (`test_nan_and_infinity_rejected` failed with 200 instead of 400). The fix was to reject non-finite values with `math.isfinite()`.

An earlier crash: the first version returned a **500 error** for 411045, because `int('')` fails on the empty `max_cod`. It also crashed when `cod_amount` was missing (`int(None)`). Both are now handled.

## What I would do with more time

- Move the data into a database and add an admin endpoint to update pincodes without restarting.
- Report data-quality problems from the CSV (duplicates, blanks, contradictions) in a validation report instead of only fixing them up at load time.
- Confirm the business rules (duplicates, blank limits, whether a pincode outside the list is serviceable) with the operations team instead of assuming.
- Add a batch endpoint for checking many pincodes at once, plus rate limiting and deployment to a public host so the panel can open a public URL.
