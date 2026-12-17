URL = "/available_airports"
VALID_HEADERS = {"X-API-Key": "test-key"}


def test_returns_only_studied_airports(predict_client, predict_main):
    response = predict_client.get(URL, headers=VALID_HEADERS)

    assert response.status_code == 200
    airports = response.json()
    assert len(airports) > 0
    assert all(airport["Airport_IATA"] in predict_main.iata_list for airport in airports)


def test_answers_503_until_the_references_exist(predict_client, monkeypatch, tmp_path):
    monkeypatch.setenv("REFERENCE_PATH", str(tmp_path))

    response = predict_client.get(URL, headers=VALID_HEADERS)

    assert response.status_code == 503


def test_rejects_missing_api_key(predict_client):
    response = predict_client.get(URL)

    assert response.status_code == 401


def test_rejects_wrong_api_key(predict_client):
    response = predict_client.get(URL, headers={"X-API-Key": "wrong-key"})

    assert response.status_code == 403


def test_blocks_the_sixteenth_request_in_a_minute(predict_client):
    for _ in range(15):
        assert predict_client.get(URL, headers=VALID_HEADERS).status_code == 200

    response = predict_client.get(URL, headers=VALID_HEADERS)

    assert response.status_code == 429
