import json
from pathlib import Path

import pytest

from computation_atlas import checker, cryptid_ladder, verifier

MANIFEST = Path("products/verifier/manifest.json")
LADDER = Path("products/verifier/cryptid-ladder.json")


def test_a_machine_string_round_trips_and_a_halt_is_canonical():
    machine = verifier.parse("1RB1LB_1LA1RH")
    assert machine.string() == "1RB1LB_1LA---"
    assert verifier.parse(machine.string()).string() == machine.string()
    champion = verifier.parse(verifier.CHAMPION)
    assert champion.string() == verifier.CHAMPION


@pytest.mark.parametrize(
    "text",
    [
        "1RB1LB_1LA",  # a five-character block
        "2RB1LB_1LA1LA",  # a symbol that is not 0 or 1
        "1XB1LB_1LA1LA",  # a direction that is not L or R
        "1RC1LB_1LA1LA",  # a target state the machine does not have
        # Eight blocks: the cryptid exhibits reach seven states, and no machine has more.
        "1RB1LB_1LA1LA_1LA1LA_1LA1LA_1LA1LA_1LA1LA_1LA1LA_1LA1LA",
    ],
)
def test_bad_machine_strings_are_refused(text):
    with pytest.raises(verifier.MachineError):
        verifier.parse(text)


def test_the_halting_transition_is_counted():
    """S(2)=6 is five moves and the sixth transition that stops the machine."""
    assert verifier.steps_to_halt(verifier.parse("1RB1LB_1LA1RH"), 64) == 6
    steps, halted, _, _, _ = verifier.simulate(verifier.parse("1RB1LB_1LA1RH"), 64)
    assert halted and steps == 6


def test_the_checker_accepts_a_true_halting_certificate_and_refuses_a_wrong_one():
    text = "1RB1LB_1LA1RH"
    assert checker.check(text, {"kind": "halts", "steps": 6})[0]
    accepted, reason = checker.check(text, {"kind": "halts", "steps": 7})
    assert not accepted and "halts at step 6" in reason


def test_the_checker_refuses_a_repeat_that_never_happens():
    text = "1RB1LB_1LA1RH"
    accepted, reason = checker.check(text, {"kind": "cycle", "start": 2, "period": 2})
    assert not accepted
    assert "halts" in reason or "does not repeat" in reason


def test_the_search_reproduces_s2():
    run = verifier.search(2)
    assert run["reproduced"] == 6
    assert run["quoted"] == 6
    # The define-on-visit enumeration of two-state machines: each one is visited once.
    assert run["machines"] == 121
    assert run["halting"] > 0 and run["certified"] > 0
    assert run["examples"]["cycler"]["certificate"]["kind"] == "cycle"
    assert run["bouncer"] > 0, "no confined cycle was found, so the bouncer count is untested"


def test_the_walk_yields_each_machine_once():
    """A halting branch used to be taken once per symbol and direction (#129).

    Counted rather than compared by set size alone: a duplicate would leave both numbers equal to
    the distinct count only if it also displaced a machine, which is not what the bug did.
    """
    for states, expected in ((2, 121), (3, 16_549)):
        machines = list(verifier.tnf_machines(states))
        assert len(machines) == len({machine.string() for machine in machines}) == expected


@pytest.fixture(scope="module")
def document():
    assert MANIFEST.exists(), "products/verifier/manifest.json is missing; run the module"
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_the_manifest_reproduces_the_small_values(document):
    runs = {run["states"]: run for run in document["runs"]}
    assert runs[2]["reproduced"] == 6
    assert runs[3]["reproduced"] == 21
    assert runs[4]["reproduced"] == 107
    for run in runs.values():
        assert run["quoted"] == run["reproduced"]
        # Nothing is lost: every machine is in exactly one class.
        decided = run["halting"] + run["certified"] + run["heuristic"] + run["undecided"]
        assert decided == run["machines"]


def test_the_manifest_records_the_champion_as_quoted_and_rerun(document):
    champion = document["champion"]
    assert champion["steps"] == champion["quoted"] == 47_176_870
    assert champion["halted"] is True
    assert "arXiv" in champion["source"]
    assert document["seed"] == verifier.LABEL_SEED


def test_the_cryptids_are_quoted_verbatim_and_left_undecided(document):
    """A cryptid is quoted, not classified: 256 steps may not produce a certificate for one."""
    cryptids = document["cryptids"]
    assert len(cryptids) == len(verifier.CRYPTIDS)
    assert {"Bigfoot", "Antihydra", "Space Needle"} <= {entry["name"] for entry in cryptids}
    for entry in cryptids:
        machine = verifier.parse(entry["string"])
        assert machine.string() == entry["string"], (
            "the string does not round-trip through the parser"
        )
        assert machine.states == entry["states"]
        assert machine.states >= 6, "a cryptid exhibit is a six- or seven-state machine"
        assert entry["source"].startswith("https://wiki.bbchallenge.org")
        assert entry["claim"], "the wiki's own words are recorded beside the machine"
        # Nothing on the page may read as a verdict about the open problem.
        assert entry["verdict"] != "certified"
        assert entry["certificate"] is None
        assert entry["checker"] is None
        # The long run is a measurement of growth, and it is recorded as one.
        trace = entry["trace"]
        assert trace["halted"] is False
        assert trace["steps"] == verifier.CRYPTID_STEPS
        assert [sample["steps"] for sample in trace["samples"]] == list(verifier.CRYPTID_SAMPLES)
        spans = [sample["span"] for sample in trace["samples"]]
        assert spans == sorted(spans), "the written tape never shrank over the run"
        assert spans[-1] > spans[0], "a cryptid's span grows; a flat one is not a cryptid"


def test_every_labelled_certificate_is_accepted_and_every_mutation_refused(document):
    assert document["labelled"], "the labelled set is empty"
    kinds = set()
    for entry in document["labelled"]:
        if entry["certificate"] is None:
            assert entry["verdict"] in {"heuristic", "undecided"}
            assert entry["mutations"] == []
            continue
        assert entry["checker"] == "accepted", entry["string"]
        assert checker.check(entry["string"], entry["certificate"])[0]
        kinds.add(entry["certificate"]["kind"])
        assert entry["mutations"], f"no mutations recorded for {entry['string']}"
        for mutation in entry["mutations"]:
            assert mutation["accepted"] is False, (entry["string"], mutation["label"])
            assert mutation["reason"], mutation["label"]
    assert kinds == {"halts", "cycle", "translation"}


def test_a_heuristic_verdict_is_never_recorded_as_certified(document):
    for entry in document["labelled"]:
        if entry["verdict"] == "heuristic":
            assert entry["certificate"] is None
            assert entry["checker"] is None


def test_the_committed_ladder_extends_the_product_through_its_budget():
    """One walk, two runs: the mirror's decade must extend the product, not restate it.

    This needs no Rust binary, only the two committed artefacts, so it runs in the pipeline job.
    Where the runs overlap the samples must be equal — including the span each decade gained — and
    the ladder must reach exactly one decade further, with growth in that decade too.
    """
    ladder = json.loads(LADDER.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert ladder["steps"] == cryptid_ladder.LADDER_STEPS
    assert ladder["generated_by"] == "crates/ca-cryptid"
    assert ladder["samples"] == sorted(set(ladder["samples"]))
    assert ladder["samples"][-1] == cryptid_ladder.LADDER_STEPS
    longer = {entry["name"]: entry for entry in ladder["machines"]}
    assert len(longer) == len(manifest["cryptids"])
    for entry in manifest["cryptids"]:
        product = entry["trace"]
        mirror = longer[entry["name"]]
        assert mirror["string"] == entry["string"]
        assert mirror["halted"] is False
        reached = [sample for sample in mirror["samples"] if sample["steps"] <= product["steps"]]
        assert reached == product["samples"], "the ladder and the product disagree where they meet"
        assert mirror["samples"][-1]["steps"] == cryptid_ladder.LADDER_STEPS
        assert mirror["samples"][-1]["span"] > mirror["samples"][-2]["span"]
