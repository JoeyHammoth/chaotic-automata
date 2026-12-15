"""The Inspector panel's product: one JSON document holding what the page is allowed to draw.

The analysis lives in :mod:`computation_atlas.inspector`; this module decides what a panel needs and
writes it with the seed that produced it, so a number on the page cannot come from a run nobody can
repeat. Fields travel as base64 of packed bits (row-major, low bit first, each row padded to a byte)
and complexities as one byte per cell, scaled by the window's peak; the layout is stated in the
document itself because a reader that has to guess an encoding is a reader that will guess wrong.

The filtered field is the domain *residue*: for a periodic domain, the cells the pattern does not
explain; for a region domain, the wall columns plus any violation. When there is no domain the
document says ``null`` rather than shipping a field that would invent structure.

The wall statistic travels with the shuffled-time null it is judged against, because the
page states the false-positive rate: a rate that lived only in a document could not be
checked against the picture beside it.
"""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

from .inspector import (
    CLAIMS,
    Domain,
    EtherDomain,
    GliderCatalogueEntry,
    PhaseDomain,
    Rule1D,
    analyse_rule110,
    calibrate_kinks,
    elementary,
    filtered_field,
    from_number,
    infer_domain,
    infer_phase_domain,
    local_causal_states,
    spacetime,
    spacetime_from,
    track,
)

PANEL_VERSION = 3
DEFAULT_RULES = (18, 30, 36, 110)
# Rule 110's glider catalogue is measured on the reference window of Cook's Figure 5 tests:
# 210 cells across, 480 steps, seed 11. The step count is what lets the slow F glider repeat.
RULE_WINDOWS = {110: (210, 480)}
ENCODINGS = {
    "bits": "base64, row-major, low bit first, each row padded to a byte",
    "levels": "base64, one byte per cell, 255 is the peak local complexity of this window",
}


def pack_bits(rows: tuple[bytes, ...] | list[bytes]) -> str:
    """Pack binary rows into base64 bytes, eight cells per byte, low bit first."""
    if not rows:
        raise ValueError("rows is empty")
    stride = (len(rows[0]) + 7) // 8
    body = bytearray()
    for row in rows:
        chunk = bytearray(stride)
        for index, value in enumerate(row):
            if value:
                chunk[index >> 3] |= 1 << (index & 7)
        body.extend(chunk)
    return base64.b64encode(bytes(body)).decode("ascii")


def unpack_bits(encoded: str, width: int, height: int) -> list[bytes]:
    """The inverse of :func:`pack_bits`, for tests and for anyone checking a product by hand."""
    stride = (width + 7) // 8
    body = base64.b64decode(encoded)
    if len(body) != stride * height:
        raise ValueError(f"expected {stride * height} bytes, found {len(body)}")
    rows = []
    for row in range(height):
        chunk = body[row * stride : (row + 1) * stride]
        rows.append(bytes((chunk[index >> 3] >> (index & 7)) & 1 for index in range(width)))
    return rows


def pack_levels(rows: tuple[tuple[float, ...], ...] | list[list[float]]) -> str:
    """Quantise a complexity field to one byte per cell, scaled by its own peak."""
    peak = max((value for row in rows for value in row), default=0.0)
    if peak <= 0:
        peak = 1.0
    body = bytearray()
    for row in rows:
        for value in row:
            body.append(max(0, min(255, int(round(255 * value / peak)))))
    return base64.b64encode(bytes(body)).decode("ascii")


def damage_field(rule: Rule1D, rows: tuple[bytes, ...]) -> tuple[bytes, ...]:
    """Twin-replica difference: a second run from the same row with one cell flipped."""
    width = len(rows[0])
    initial = bytearray(rows[0])
    initial[width // 2] ^= 1
    twin = spacetime_from(rule, bytes(initial), len(rows) - 1)
    return tuple(
        bytes(a ^ b for a, b in zip(row, other, strict=True))
        for row, other in zip(rows, twin, strict=True)
    )


def _centre(shape: tuple[int, ...]) -> int:
    return round(sum(shape) / len(shape))


def _claim_payload(number: int) -> dict[str, object] | None:
    found = CLAIMS.get(number)
    if found is None:
        return None
    return {"text": found.text, "source": found.source, "verified": found.verified}


def _domain_payload(domain: Domain | None) -> dict[str, object] | None:
    if domain is None:
        return None
    return {
        "description": domain.describe(),
        "pattern": [None if value is None else int(value) for value in domain.pattern],
        "coverage": domain.coverage,
        "period": domain.period,
    }


def _region_payload(region: PhaseDomain | None) -> dict[str, object] | None:
    if region is None:
        return None
    return {
        "description": region.describe(),
        "walls_mean": region.walls_mean,
        "wall_fraction": region.wall_fraction,
        "rows": region.rows,
    }


def _ether_payload(domain: EtherDomain) -> dict[str, object]:
    return {
        "description": domain.describe(),
        "pattern": list(domain.pattern),
        "spatial_period": domain.spatial_period,
        "time_period": domain.time_period,
        "drift": domain.drift,
        "rows": domain.rows,
        "coverage": round(domain.coverage, 4),
    }


def _catalogue_payload(entry: GliderCatalogueEntry) -> dict[str, object]:
    return {
        "name": entry.name,
        "period": [entry.period[0], entry.period[1]],
        "velocity": round(entry.velocity, 4),
        "detections": entry.detections,
        "tracks": entry.tracks,
    }


def _kinks_payload(
    number: int, *, width: int, steps: int, seed: int, settle: int
) -> dict[str, object] | None:
    """The wall statistic with its shuffled-time null, or ``None`` when there is no period.

    A rule with no region domain has no period to tile a null at, so there is nothing to
    calibrate and the page says nothing rather than showing a zero it did not measure.
    """
    found = calibrate_kinks(number, width=width, steps=steps, seed=seed, settle=settle)
    if found.period < 2:
        return None
    return {
        "period": found.period,
        "hold": found.hold,
        "seeds": found.seeds,
        "alpha": found.alpha,
        "real": list(found.real),
        "null": list(found.null),
        "real_mean": found.real_mean,
        "null_mean": found.null_mean,
        "false_positive_rate": found.false_positive_rate,
        "passes": found.passes,
    }


def build(
    number: int,
    *,
    width: int = 128,
    steps: int = 96,
    seed: int = 11,
    settle: int = 8,
    radius: int = 1,
    min_cells: int = 2,
) -> dict[str, object]:
    """One rule's panel document. Same arguments, same bytes: the seed travels with the figures.

    The wall statistic's shuffled-time null is calibrated at the same window, except for a
    radius-2 rule, which that calibration does not cover.
    """
    rule = elementary(number) if radius == 1 else from_number(number, radius)
    rows = spacetime(rule, width, steps, seed)
    observed = rows[settle:]
    states = local_causal_states(rows)
    anatomy = analyse_rule110(observed) if number == 110 and radius == 1 else None
    if anatomy is not None:
        domain = None
        region = None
        residue = anatomy.residue
        tracked = None
        kinks = None
        tracks = [
            {
                "id": glider.ident,
                "glider": glider.name,
                "start": glider.start,
                "end": glider.end,
                "lifetime": glider.lifetime,
                "velocity": round(glider.velocity, 4),
                "period": [glider.period[0], glider.period[1]],
                "cells": len(glider.samples),
                "rows": [[int(time), centre] for time, centre in glider.samples],
            }
            for glider in anatomy.tracks
        ]
        collisions = [
            {
                "time": event.time,
                "kind": event.kind,
                "inputs": list(event.inputs),
                "outputs": list(event.outputs),
            }
            for event in anatomy.collisions
        ]
        traveling = _ether_payload(anatomy.domain)
        catalogue = [_catalogue_payload(entry) for entry in anatomy.catalogue]
    else:
        domain = infer_domain(rows)
        region = infer_phase_domain(observed)
        residue = filtered_field(observed, domain, region)
        tracked = track(residue, min_cells=min_cells) if residue is not None else None
        kinks = (
            _kinks_payload(number, width=width, steps=steps, seed=seed, settle=settle)
            if radius == 1 and (domain is not None or region is not None)
            else None
        )
        tracks = []
        if tracked is not None:
            tracks = [
                {
                    "id": particle.ident,
                    "start": particle.start,
                    "end": particle.end,
                    "lifetime": particle.lifetime,
                    "velocity": particle.velocity,
                    "period": None if particle.period is None else list(particle.period),
                    "cells": particle.cells,
                    "rows": [
                        [particle.start + offset, _centre(shape)]
                        for offset, shape in enumerate(particle.shapes)
                    ],
                }
                for particle in tracked.particles
            ]
        collisions = []
        if tracked is not None:
            collisions = [
                {
                    "time": event.time,
                    "kind": event.kind,
                    "inputs": list(event.inputs),
                    "outputs": list(event.outputs),
                }
                for event in tracked.collisions
            ]
        traveling = None
        catalogue = []

    return {
        "version": PANEL_VERSION,
        "rule": number,
        "width": width,
        "steps": steps,
        "seed": seed,
        "settle": settle,
        "radius": radius,
        "support": {
            "dimension": "1D binary",
            "radius": radius,
            "note": "1D binary radius 1-2 only; radius 3+ and 2D reconstruction are out of scope",
        },
        "claim": _claim_payload(number),
        "periodic": _domain_payload(domain),
        "region": _region_payload(region),
        "traveling": traveling,
        "catalogue": catalogue,
        "kinks": kinks,
        "encodings": ENCODINGS,
        "fields": {
            "raw": pack_bits(observed),
            "filtered": None if residue is None else pack_bits(residue),
            "complexity": pack_levels(states.complexity[settle:]),
            "damage": pack_bits(damage_field(rule, observed)),
        },
        "tracks": tracks,
        "collisions": collisions,
        "states": {
            "count": states.count,
            "past": states.past,
            "future": states.future,
            "undecided": states.undecided,
        },
    }


def _rule_window(number: int, width: int, steps: int) -> tuple[int, int]:
    """The committed window for a rule, when the caller left the shared default window in place."""
    if number in RULE_WINDOWS and (width, steps) == (128, 96):
        return RULE_WINDOWS[number]
    return width, steps


def build_document(
    rules: tuple[int, ...] = DEFAULT_RULES,
    *,
    width: int = 128,
    steps: int = 96,
    seed: int = 11,
    settle: int = 8,
) -> dict[str, object]:
    entries = []
    for number in rules:
        entry_width, entry_steps = _rule_window(number, width, steps)
        entries.append(
            build(number, width=entry_width, steps=entry_steps, seed=seed, settle=settle)
        )
    return {
        "version": PANEL_VERSION,
        "generator": "python -m computation_atlas.panel",
        "seed": seed,
        "width": width,
        "steps": steps,
        "settle": settle,
        "rules": entries,
    }


def serialize(document: dict[str, object]) -> str:
    """The canonical text of a panel document: sorted keys, one-space indent, trailing newline.

    The writer and the staleness check both go through here, so the format lives in one place and a
    committed product can be compared against a rebuild without either side drifting.
    """
    return json.dumps(document, sort_keys=True, indent=1) + "\n"


def write_panel(
    out_dir: str | Path,
    rules: tuple[int, ...] = DEFAULT_RULES,
    *,
    width: int = 128,
    steps: int = 96,
    seed: int = 11,
    settle: int = 8,
) -> Path:
    document = build_document(rules, width=width, steps=steps, seed=seed, settle=settle)
    path = Path(out_dir) / "panel.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialize(document), encoding="utf-8", newline="\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the Inspector panel product.")
    parser.add_argument(
        "--out", default="products/inspector", help="directory to write panel.json into"
    )
    parser.add_argument("--rules", default=",".join(str(rule) for rule in DEFAULT_RULES))
    parser.add_argument("--width", type=int, default=128)
    parser.add_argument("--steps", type=int, default=96)
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--settle", type=int, default=8)
    args = parser.parse_args(argv)
    rules = tuple(int(part) for part in args.rules.split(",") if part.strip())
    path = write_panel(
        args.out, rules, width=args.width, steps=args.steps, seed=args.seed, settle=args.settle
    )
    print(path)
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised by the pipeline, not by pytest
    raise SystemExit(main())
