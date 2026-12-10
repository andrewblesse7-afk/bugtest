from research_compare import basic_checker, scores


def test_status_only_and_exact_label_scoring():
    assert basic_checker(404, 404) == []
    assert basic_checker(None, 200) == ["No HTTP Response"]
    metrics = scores([{"Slow Response"}, {"Timeout"}, set(), set()],
                     [[], ["No HTTP Response"], [], ["Unexpected Status"]])
    assert metrics == dict(failure_detection_rate=.5, classification_accuracy=0, false_positive_rate=.5)
