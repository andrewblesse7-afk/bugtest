from analyzer import status_matches


def test_expected_not_found_passes():
    assert status_matches(actual_status=404, expected_status=404)


def test_unexpected_success_status_fails():
    assert not status_matches(actual_status=200, expected_status=201)


def test_json_and_time_rules():
    from analyzer import classify_json, classify_response_time
    for payload in ('{}', '[]', 'null', '"NaN"'):
        assert classify_json(payload,True)==[]
    for payload in ('{', '', 'NaN', 'Infinity'):
        assert classify_json(payload,True)==["Malformed JSON"]
    assert classify_json("html",False)==[]
    assert classify_response_time(2000,2000)==[]
    assert classify_response_time(2000.1,2000)==["Slow Response"]
