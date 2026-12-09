from app import app

client = app.test_client()


def get(query):
    r = client.get("/serviceability?" + query)
    return r.status_code, r.get_json()


def test_cod_allowed_within_limit():
    code, body = get("pincode=560020&cod_amount=1200")
    assert code == 200 and body["serviceable"] and body["cod_allowed"]


def test_cod_limit_is_inclusive():
    code, body = get("pincode=560020&cod_amount=5000")
    assert body["cod_allowed"] is True


def test_cod_over_limit():
    code, body = get("pincode=560020&cod_amount=5001")
    assert body["serviceable"] and not body["cod_allowed"]
    assert "exceeds" in body["reason"]


def test_cod_not_available():
    code, body = get("pincode=560014&cod_amount=100")
    assert body["serviceable"] and not body["cod_allowed"]


def test_not_serviceable_overrides_cod_flag():
    # CSV says serviceable=N but cod_allowed=Y: COD must still be false
    code, body = get("pincode=560023&cod_amount=100")
    assert not body["serviceable"] and not body["cod_allowed"]


def test_unknown_pincode():
    code, body = get("pincode=560034&cod_amount=1200")
    assert code == 200 and not body["serviceable"]
    assert "network" in body["reason"]


def test_duplicate_pincode_uses_stricter_row():
    code, body = get("pincode=411001&cod_amount=500")
    assert body["serviceable"] and not body["cod_allowed"]


def test_empty_max_cod_does_not_crash():
    code, body = get("pincode=411045&cod_amount=500")
    assert code == 200 and not body["cod_allowed"]


def test_missing_cod_amount_is_prepaid():
    code, body = get("pincode=560020")
    assert code == 200 and body["serviceable"] and body["cod_allowed"] is None


def test_bad_inputs_return_400():
    for q in ["", "pincode=abc", "pincode=5600", "pincode=560020&cod_amount=abc",
              "pincode=560020&cod_amount=-5"]:
        code, _ = get(q)
        assert code == 400, q


def test_nan_and_infinity_rejected():
    for q in ["pincode=560020&cod_amount=nan", "pincode=560020&cod_amount=inf"]:
        code, _ = get(q)
        assert code == 400, q
