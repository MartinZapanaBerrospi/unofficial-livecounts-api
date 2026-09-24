import pytest

from app.format import compact, duration, md, next_goal, num, signed


def test_num_and_signed():
    assert num(162984180) == "162.984.180"
    assert signed(1234) == "+1.234"
    assert signed(-5) == "−5"
    assert signed(0) == "0"


@pytest.mark.parametrize("n, text", [
    (950, "950"), (1400, "1,4 mil"), (170_000_000, "170 M"), (5_200_000, "5,2 M"),
    (140_706_858_532, "141 mil M"), (1_500_000_000, "1,5 mil M"),
])
def test_compact(n, text):
    assert compact(n) == text


@pytest.mark.parametrize("n, goal", [
    (518_941_416, 520_000_000), (162_984_180, 170_000_000), (1356, 1400), (7, 10), (0, 10),
])
def test_next_goal(n, goal):
    assert next_goal(n) == goal


@pytest.mark.parametrize("seconds, text", [(42, "42 s"), (150, "2 min"), (3900, "1 h 5 min"), (7200, "2 h"),
                                           (3 * 86400, "3 días"),
                                           (1433 * 86400, "3 años")])
def test_duration(seconds, text):
    assert duration(seconds) == text


def test_markdown_is_escaped():
    assert md("**hola** [x](y) :red[z]") == r"\*\*hola\*\* \[x\]\(y\) \:red\[z\]"
