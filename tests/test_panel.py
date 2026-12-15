"""The panel product: what the page is allowed to draw, and what it must refuse to draw."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from computation_atlas.panel import (
    build,
    build_document,
    filtered_field,
    pack_bits,
    serialize,
    unpack_bits,
)


def test_bit_packing_round_trips_a_ragged_width() -> None:
    rows = [bytes([0, 1] * 5 + [1]), bytes([1] * 11)]
    assert unpack_bits(pack_bits(rows), 11, 2) == rows


def test_rule_18_ships_a_verified_claim_and_a_residue() -> None:
    panel = build(18, width=128, steps=96, seed=11)
    assert panel["claim"] is not None
    assert panel["claim"]["verified"] is True
    assert panel["region"] is not None
    assert panel["region"]["wall_fraction"] <= 0.125
    assert panel["fields"]["filtered"] is not None
    assert panel["fields"]["raw"] != panel["fields"]["filtered"]
    assert panel["tracks"], "the wall residue is what a visitor clicks"


def test_rule_30_ships_no_domain_and_no_invented_field() -> None:
    panel = build(30, width=128, steps=96, seed=11)
    assert panel["claim"] is None
    assert panel["periodic"] is None
    assert panel["region"] is None
    assert panel["fields"]["filtered"] is None, (
        "no domain means nothing to filter, not an empty picture"
    )
    assert panel["tracks"] == []
    assert panel["collisions"] == []


def test_rule_36_is_recovered_by_both_detectors() -> None:
    panel = build(36, width=128, steps=96, seed=11)
    assert panel["periodic"] is not None
    assert panel["periodic"]["pattern"] == [0, None, None, 0]
    assert panel["region"] is not None
    assert panel["region"]["wall_fraction"] <= 0.125
    assert panel["fields"]["filtered"] is not None


def test_rule_18_ships_the_wall_null_the_page_states() -> None:
    panel = build(18, width=64, steps=40, seed=3)
    walls = panel["kinks"]
    assert walls is not None
    assert walls["period"] == 2
    assert len(walls["real"]) == len(walls["null"]) == walls["seeds"]
    hits = sum(1 for value in walls["null"] if value >= walls["real_mean"])
    assert walls["false_positive_rate"] == hits / walls["seeds"]
    separates = walls["real_mean"] > walls["null_mean"]
    assert walls["passes"] == (separates and walls["false_positive_rate"] <= walls["alpha"])


def test_a_rule_without_a_period_ships_no_wall_claim() -> None:
    assert build(30, width=64, steps=40, seed=3)["kinks"] is None


def test_every_field_decodes_to_the_window_the_metadata_claims() -> None:
    panel = build(18, width=64, steps=40, seed=5)
    width, rows = panel["width"], panel["steps"] + 1 - panel["settle"]
    assert len(unpack_bits(panel["fields"]["raw"], width, rows)) == rows
    assert len(unpack_bits(panel["fields"]["filtered"], width, rows)) == rows
    assert len(unpack_bits(panel["fields"]["damage"], width, rows)) == rows


def test_the_product_is_deterministic_for_a_seed() -> None:
    first = build_document((18, 30), width=64, steps=40, seed=3)
    again = build_document((18, 30), width=64, steps=40, seed=3)
    other = build_document((18, 30), width=64, steps=40, seed=4)
    assert json.dumps(first, sort_keys=True) == json.dumps(again, sort_keys=True)
    assert json.dumps(first, sort_keys=True) != json.dumps(other, sort_keys=True)


def test_damage_starts_at_the_flipped_cell() -> None:
    panel = build(18, width=64, steps=32, seed=9)
    rows = unpack_bits(panel["fields"]["damage"], 64, panel["steps"] + 1 - panel["settle"])
    assert sum(rows[0]) == 1, "one flipped cell on the first observed row"
    assert sum(rows[-1]) >= sum(rows[0]), "damage spreads, it does not shrink"


REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(
    not (REPO_ROOT / "products" / "inspector").exists(),
    reason="the committed panel product is absent",
)
def test_committed_panel_matches_its_generator() -> None:
    """The page draws committed figures, so the committed figures must still be reproducible."""
    committed = (REPO_ROOT / "products" / "inspector" / "panel.json").read_text(encoding="utf-8")
    document = json.loads(committed)
    rebuilt = build_document(
        tuple(entry["rule"] for entry in document["rules"]),
        width=document["width"],
        steps=document["steps"],
        seed=document["seed"],
        settle=document["settle"],
    )
    assert serialize(rebuilt) == committed, (
        "products/inspector/panel.json is stale; rerun python -m computation_atlas.panel"
    )


def test_a_rule_with_no_domain_has_no_residue_argument_to_make() -> None:
    from computation_atlas.inspector import elementary, infer_domain, infer_phase_domain, spacetime

    rows = spacetime(elementary(30), 64, 40, 11)
    assert filtered_field(rows[8:], infer_domain(rows), infer_phase_domain(rows[8:])) is None

def test_ether_domain_and_residue_follow_exact_ether_runs() -> None:
    from computation_atlas.inspector import (
        ETHER,
        elementary,
        ether_residue,
        infer_ether_domain,
        spacetime_from,
    )

    rows = spacetime_from(elementary(110), bytes(ETHER * 10), 4)
    domain = infer_ether_domain(rows)
    assert domain is not None
    assert domain.coverage == 1.0
    assert sum(sum(row) for row in ether_residue(rows)) == 0

    broken = bytearray(ETHER * 10)
    broken[30] ^= 1
    rows = spacetime_from(elementary(110), bytes(broken), 4)
    assert sum(sum(row) for row in ether_residue(rows)) > 0


def test_rule_110_ships_ether_domain_catalogue_tracks_and_meetings() -> None:
    panel = build(110, width=210, steps=480, seed=11)
    assert panel["version"] == 3
    assert panel["claim"] is not None and panel["claim"]["verified"] is True
    assert panel["periodic"] is None
    assert panel["region"] is None
    assert panel["kinks"] is None
    traveling = panel["traveling"]
    assert traveling is not None
    assert traveling["spatial_period"] == 14
    assert traveling["time_period"] == 7
    assert traveling["drift"] == 4
    assert traveling["pattern"] == [0, 0, 0, 1, 0, 0, 1, 1, 0, 1, 1, 1, 1, 1]
    assert traveling["coverage"] > 0.5
    assert panel["fields"]["filtered"] is not None
    width, rows = panel["width"], panel["steps"] + 1 - panel["settle"]
    assert len(unpack_bits(panel["fields"]["raw"], width, rows)) == rows
    assert len(unpack_bits(panel["fields"]["filtered"], width, rows)) == rows
    assert len(unpack_bits(panel["fields"]["damage"], width, rows)) == rows

    catalogue = {entry["name"]: entry for entry in panel["catalogue"]}
    assert list(catalogue) == ["A", "B", "C", "D", "E", "F"]
    assert {name: entry["period"] for name, entry in catalogue.items()} == {
        "A": [3, 2],
        "B": [4, -2],
        "C": [7, 0],
        "D": [10, 2],
        "E": [15, -4],
        "F": [36, -4],
    }
    assert all(entry["detections"] > 0 for entry in catalogue.values())
    assert all(
        abs(entry["velocity"] - entry["period"][1] / entry["period"][0]) < 1e-4
        for entry in catalogue.values()
    )

    assert panel["tracks"], "rule 110 must show its glider tracks"
    for track in panel["tracks"]:
        assert track["glider"] in catalogue
        assert track["period"] == catalogue[track["glider"]]["period"]
        assert track["rows"]
    ids = {track["id"]: track["glider"] for track in panel["tracks"]}
    for event in panel["collisions"]:
        assert event["kind"] == "meeting"
        assert any(ids[a] != ids[b] for a in event["inputs"] for b in event["outputs"])
