from analyzer import status_matches


def test_expected_not_found_passes():
    assert status_matches(actual_status=404, expected_status=404)


def test_unexpected_success_status_fails():
    assert not status_matches(actual_status=200, expected_status=201)
