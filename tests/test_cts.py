import pytest

from computation_atlas.cts import CyclicTagSystem, parse_program, run


def naive(system: CyclicTagSystem, max_steps: int) -> tuple[list[tuple[str, int, str]], bool]:
    """An independent loop for the same semantics, used as the differential reference."""
    word = system.initial
    steps: list[tuple[str, int, str]] = []
    for index in range(max_steps):
        if not word:
            return steps, True
        read = word[0]
        word = word[1:]
        production = index % len(system.productions)
        if read == "1":
            word += system.productions[production]
        steps.append((read, production, word))
        if not word:
            return steps, True
    return steps, False


def test_validation_refuses_nonsense() -> None:
    with pytest.raises(ValueError, match="at least one production"):
        CyclicTagSystem((), "1")
    with pytest.raises(ValueError, match="production 1"):
        CyclicTagSystem(("1", "2"), "1")
    with pytest.raises(ValueError, match="initial dataword"):
        CyclicTagSystem(("1",), "10x")
    with pytest.raises(ValueError, match="max_steps"):
        run(CyclicTagSystem(("1",), "1"), 0)


def test_parse_program_reads_two_lines_and_ignores_comments() -> None:
    system = parse_program("# small example\n\n101\n1, 011  0\n")
    assert system.initial == "101"
    assert system.productions == ("1", "011", "0")
    with pytest.raises(ValueError, match="two lines"):
        parse_program("101")
    with pytest.raises(ValueError, match="two lines"):
        parse_program("101\n1\n0")


def test_cursor_advances_on_zero_and_one() -> None:
    system = CyclicTagSystem(("11", "0", "01"), "101")
    trace = run(system, 10)
    assert [step.word_before for step in trace.steps[:3]] == ["101", "0111", "111"]
    assert [step.read for step in trace.steps[:3]] == ["1", "0", "1"]
    assert [step.production for step in trace.steps[:3]] == [0, 1, 2]
    assert [step.appended for step in trace.steps[:3]] == ["11", "", "01"]
    assert [step.word_after for step in trace.steps[:3]] == ["0111", "111", "1101"]
    assert trace.steps[0].step == 0
    assert trace.steps[0].word_after == "0111"


def test_empty_word_halts_without_a_step() -> None:
    trace = run(CyclicTagSystem(("1",), ""), 5)
    assert trace.halted and not trace.undecided
    assert trace.stop_reason == "halted"
    assert trace.steps == ()
    assert trace.word == ""
    assert trace.cursor == 0


def test_empty_production_can_empty_the_word() -> None:
    trace = run(CyclicTagSystem(("",), "1"), 5)
    assert trace.stop_reason == "halted"
    assert len(trace.steps) == 1
    assert trace.steps[0].appended == ""
    assert trace.word == ""


def test_cap_hit_is_undecided_not_halting() -> None:
    trace = run(CyclicTagSystem(("1",), "1"), 5)
    assert trace.stop_reason == "cap"
    assert trace.undecided and not trace.halted
    assert len(trace.steps) == 5
    assert trace.word == "1"
    assert trace.cursor == 0


def test_a_halting_program_stops_before_its_cap() -> None:
    trace = run(CyclicTagSystem(("",), "10"), 10)
    assert trace.stop_reason == "halted"
    assert [step.word_after for step in trace.steps] == ["0", ""]
    assert trace.cursor == 0


def test_battery_agrees_with_the_independent_loop() -> None:
    programs = [
        (("1",), "1"),
        (("1", "001"), "101"),
        (("11", "0", "01"), "101"),
        (("10", "0"), "1101"),
        (("01", "1", "001"), "10011"),
        (("", "1"), "0110"),
    ]
    for productions, initial in programs:
        system = CyclicTagSystem(productions, initial)
        for max_steps in (1, 4, 12, 40):
            trace = run(system, max_steps)
            expected, expected_halt = naive(system, max_steps)
            assert len(trace.steps) == len(expected)
            assert [
                (step.read, step.production, step.word_after) for step in trace.steps
            ] == expected
            assert trace.halted == expected_halt
            assert trace.undecided == (not expected_halt and len(expected) == max_steps)
            assert trace.word == (expected[-1][2] if expected else initial)
            assert (trace.cursor == len(trace.steps) % len(productions))


def test_runs_are_deterministic_and_longer_caps_extend_the_prefix() -> None:
    system = CyclicTagSystem(("1", "001"), "101")
    short = run(system, 3)
    long = run(system, 8)
    assert short == run(system, 3)
    assert long.steps[: len(short.steps)] == short.steps
    assert short.undecided and long.undecided
    assert short.word == long.steps[2].word_after
