import json
import struct
from pathlib import Path

import pytest

from computation_atlas.embed import (
    COMPACT_DIMS,
    HEADER_BYTES,
    MAGIC,
    MODEL_ID,
    MODEL_REVISION,
    PROMPTS,
    RULES,
    TOP_K,
    VERSION,
    capture_steps,
    chart_index,
    chart_rule,
    decode_vectors,
    encode_vectors,
)

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "products" / "embeddings"


def test_chart_order_matches_the_atlas_manifest() -> None:
    # Life is at birth_index 15, survival_index 8 in products/atlas/manifest.json.
    assert chart_index(15, 8) == 8 * 512 + 15
    assert chart_rule(chart_index(15, 8)) == "B3/S23"
    assert chart_rule(chart_index(7, 0)) == "B2/S"
    assert chart_index(0, 0) == 0
    assert chart_index(511, 511) == RULES - 1
    with pytest.raises(ValueError):
        chart_index(512, 0)
    with pytest.raises(ValueError):
        chart_index(0, -1)
    with pytest.raises(ValueError):
        chart_rule(RULES)


def test_filmstrip_capture_steps_are_after_warmup() -> None:
    steps = capture_steps()
    assert steps == (24, 32, 40, 48, 56, 64, 72, 80)
    assert len(steps) == 8


def test_embedding_format_round_trips_and_refuses_bad_files() -> None:
    rows = [[0.0, 1.0, -2.5], [0.5, 0.25, 4.0]]
    data = encode_vectors(rows)
    assert data[:4] == MAGIC
    assert struct.unpack_from("<III", data, 4) == (VERSION, 2, 3)
    assert len(data) == HEADER_BYTES + 2 * 3 * 2
    rules, dims, decoded = decode_vectors(data)
    assert (rules, dims) == (2, 3)
    for got_row, want_row in zip(decoded, rows, strict=True):
        assert got_row == pytest.approx(want_row)

    with pytest.raises(ValueError, match="shorter"):
        decode_vectors(data[:8])
    with pytest.raises(ValueError, match="magic"):
        decode_vectors(b"XXXX" + data[4:])
    with pytest.raises(ValueError, match="schema"):
        decode_vectors(MAGIC + struct.pack("<III", 99, 1, 1) + b"\x00\x00")
    with pytest.raises(ValueError, match="expected 12 bytes"):
        decode_vectors(data[:-1])
    with pytest.raises(ValueError, match="same number"):
        encode_vectors([[1.0], [1.0, 2.0]])


def test_committed_embedding_product_names_model_seed_gpu_and_cost() -> None:
    manifest_path = PRODUCT / "manifest.json"
    assert manifest_path.exists(), "run the GPU job to write products/embeddings"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema"] == 1
    assert manifest["kind"] == "embeddings"
    assert manifest["version"] == VERSION
    assert manifest["rules"] == RULES
    model = manifest["model"]
    assert model["name"] == MODEL_ID
    assert model["revision"] == MODEL_REVISION
    assert model["license"].startswith("MIT")
    assert manifest["seed"] == 11
    assert manifest["filmstrip"]["capture_steps"] == list(capture_steps())
    gpu = manifest["gpu"]
    assert gpu["name"] and gpu["memory_mib"] > 0
    cost = manifest["cost"]
    assert cost["rules"] == RULES
    assert cost["total_seconds"] > 0
    for key in ("model_load_seconds", "simulation_seconds", "embedding_seconds"):
        assert cost[key] >= 0

    reduction = manifest["reduction"]
    assert reduction["embed2d_dims"] == 2
    assert reduction["compact_dims"] == COMPACT_DIMS
    assert 16 <= COMPACT_DIMS <= 32
    assert reduction["explained_variance_ratio"]

    files = manifest["files"]
    embed2d = (PRODUCT / files["embed2d"]["path"]).read_bytes()
    vectors = (PRODUCT / files["vectors"]["path"]).read_bytes()
    prompts = (PRODUCT / files["prompts"]["path"]).read_bytes()
    assert len(embed2d) == HEADER_BYTES + RULES * 2 * 2
    assert len(vectors) == HEADER_BYTES + RULES * COMPACT_DIMS * 2
    assert files["embed2d"]["shape"] == [RULES, 2]
    assert files["vectors"]["shape"] == [RULES, COMPACT_DIMS]
    assert files["vectors"]["dtype"] == "float16"
    assert struct.unpack_from("<4sIII", embed2d) == (MAGIC, VERSION, RULES, 2)
    assert struct.unpack_from("<4sIII", vectors) == (MAGIC, VERSION, RULES, COMPACT_DIMS)

    payload = json.loads(prompts.decode("utf-8"))
    assert [entry["text"] for entry in payload["prompts"]] == list(PROMPTS)
    assert payload["top_k"] == TOP_K
    for entry in payload["prompts"]:
        results = entry["results"]
        assert len(results) == TOP_K
        assert len({item["index"] for item in results}) == TOP_K
        similarities = [item["similarity"] for item in results]
        assert similarities == sorted(similarities, reverse=True)
        assert all(0 <= item["index"] < RULES for item in results)
        assert all(item["rule"].startswith("B") and "/S" in item["rule"] for item in results)
