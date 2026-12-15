"""M1 foundation-model embedding job: rollout filmstrips, CLIP, PCA and prompt search.

Decision #213 runs the full job on a GPU for all 262,144 Life-like rules and ships the
result; no stratified CPU subsample is shipped. The job renders a roll-out filmstrip per
rule (8 frames of 64 x 64, tiled 4 across and 2 down), embeds it with OpenAI CLIP ViT-B/32,
reduces the 512-dimensional embeddings to 2D with PCA for an alternative layout and to a
16-dimensional fp16 vector for nearest-neighbour search, and precomputes the top 20 rules
for each curated text prompt. No text model ships to the browser.

The binary files use a 16-byte little-endian header ``<4sIII``: magic ``CAEM``, version 1,
rule count and vector dimensions, followed by row-major float16 values in atlas chart order
(``index = survival_index * 512 + birth_index``, both Gray-coded axes).

Run with a CUDA environment::

    python -m computation_atlas.embed --out products/embeddings

The heavy imports (torch, transformers) happen inside :func:`run_job`, so the pure-Python
helpers and tests run without the GPU stack.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import struct
import subprocess
import time
from pathlib import Path

from .reference import soup
from .space import CHART, rule_at

MODEL_ID = "openai/clip-vit-base-patch32"
MODEL_REVISION = "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
MODEL_LICENSE = "MIT (OpenAI CLIP repository, https://github.com/openai/CLIP/blob/main/LICENSE)"
EMBED_DIM = 512
COMPACT_DIMS = 16
RULES = CHART * CHART
SEED = 11
DENSITY_PERCENT = 30
LATTICE = 64
WARM = 24
CADENCE = 8
FRAMES = 8
FILMSTRIP_COLUMNS = 4
FILMSTRIP_ROWS = 2
TOP_K = 20
MAGIC = b"CAEM"
VERSION = 1
HEADER = struct.Struct("<4sIII")
HEADER_BYTES = HEADER.size
PROMPTS: tuple[str, ...] = (
    "gliders",
    "spaceships and moving patterns",
    "still lifes",
    "periodic oscillators",
    "stripes",
    "cell-like blobs",
    "chaotic noise",
    "explosive growth",
    "ordered crystals",
    "traveling waves",
    "sparse dots",
    "empty space",
)


def capture_steps() -> tuple[int, ...]:
    """The steps at which the 8 filmstrip frames are captured, after the warm-up."""
    return tuple(WARM + index * CADENCE for index in range(FRAMES))


def chart_index(birth_index: int, survival_index: int) -> int:
    """Row-major atlas index for a chart position: y is survival, x is birth."""
    if not 0 <= birth_index < CHART:
        raise ValueError(f"birth index {birth_index} is outside 0..{CHART - 1}")
    if not 0 <= survival_index < CHART:
        raise ValueError(f"survival index {survival_index} is outside 0..{CHART - 1}")
    return survival_index * CHART + birth_index


def chart_rule(index: int) -> str:
    """Canonical ``B/S`` rule name at a row-major atlas index."""
    if not 0 <= index < RULES:
        raise ValueError(f"atlas index {index} is outside 0..{RULES - 1}")
    return rule_at(index % CHART, index // CHART).canonical()


def encode_vectors(rows: list[list[float]], dims: int | None = None) -> bytes:
    """Encode small row-major vectors in the product format (used by tests and writers)."""
    if not rows:
        raise ValueError("rows is empty")
    width = len(rows[0]) if dims is None else dims
    if width < 1:
        raise ValueError("dims must be at least 1")
    if any(len(row) != width for row in rows):
        raise ValueError("every row must have the same number of values")
    header = HEADER.pack(MAGIC, VERSION, len(rows), width)
    body = struct.pack(f"<{len(rows) * width}e", *(float(v) for row in rows for v in row))
    return header + body


def decode_vectors(data: bytes) -> tuple[int, int, list[list[float]]]:
    """Decode the embedding product format and refuse unknown versions or short bodies."""
    if len(data) < HEADER_BYTES:
        raise ValueError("file is shorter than an embedding header")
    magic, version, rules, dims = HEADER.unpack_from(data)
    if magic != MAGIC:
        raise ValueError(f"not an embedding file: magic is {magic!r}")
    if version != VERSION:
        raise ValueError(f"embedding schema {version} is not supported; expected {VERSION}")
    expected = rules * dims * 2
    body = data[HEADER_BYTES:]
    if len(body) != expected:
        raise ValueError(f"expected {expected} bytes of samples, found {len(body)}")
    values = struct.unpack(f"<{rules * dims}e", body)
    rows = [list(values[start : start + dims]) for start in range(0, len(values), dims)]
    return rules, dims, rows


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _write_tensor(path: Path, tensor: object, rules: int, dims: int) -> dict[str, object]:
    """Write a float16 torch tensor with the product header and return its file record."""
    import torch

    array = tensor.to(torch.float16).contiguous().cpu().numpy().astype("<f2", copy=False)
    body = array.tobytes()
    header = HEADER.pack(MAGIC, VERSION, rules, dims)
    data = header + body
    path.write_bytes(data)
    return {
        "path": path.name,
        "sha256": _sha256(data),
        "bytes": len(data),
        "shape": [rules, dims],
        "dtype": "float16",
        "header_bytes": HEADER_BYTES,
    }


def _neighbour_count(state: object) -> object:
    """Toroidal 8-neighbour count for a bool tensor [batch, 64, 64], as uint8."""
    import torch
    import torch.nn.functional as functional

    cells = state.to(torch.float32).unsqueeze(1)
    padded = functional.pad(cells, (1, 1, 1, 1), mode="circular")
    kernel = torch.ones((1, 1, 3, 3), dtype=torch.float32, device=state.device)
    total = functional.conv2d(padded, kernel)
    return (total - cells).squeeze(1).to(torch.uint8)


def _filmstrip_grid(frames: list[object], batch: int) -> object:
    """Tile 8 frames as a 4 x 2 grid of 64 x 64 cells: a [batch, 1, 256, 256] float tensor."""
    import torch

    height = LATTICE * FILMSTRIP_ROWS
    width = LATTICE * FILMSTRIP_COLUMNS
    grid = torch.zeros((batch, 1, height, width), dtype=torch.float32, device=frames[0].device)
    for index, frame in enumerate(frames):
        row = (index // FILMSTRIP_COLUMNS) * LATTICE
        column = (index % FILMSTRIP_COLUMNS) * LATTICE
        grid[:, 0, row : row + LATTICE, column : column + LATTICE] = frame.to(torch.float32)
    return grid


def run_job(
    out_dir: str | Path,
    *,
    device: str = "cuda",
    sim_batch: int = 2048,
    clip_batch: int = 512,
) -> dict[str, object]:
    """Run the full GPU job for all 262,144 rules and write the product directory."""
    started = time.perf_counter()
    import torch
    from transformers import CLIPModel, CLIPProcessor
    from transformers.utils import logging as transformers_logging

    transformers_logging.set_verbosity_error()
    transformers_logging.disable_progress_bar()

    if not torch.cuda.is_available():
        raise RuntimeError("the embedding job requires a CUDA GPU; no CPU subsample is shipped (#213)")
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    device = torch.device(device)
    torch.backends.cuda.matmul.allow_tf32 = False

    load_started = time.perf_counter()
    model = CLIPModel.from_pretrained(MODEL_ID, revision=MODEL_REVISION).to(device).eval()
    processor = CLIPProcessor.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    model_load_seconds = time.perf_counter() - load_started

    image_processor = getattr(processor, "image_processor", None) or getattr(
        processor, "feature_extractor", None
    )
    mean_values = getattr(processor, "image_mean", None) or image_processor.image_mean
    std_values = getattr(processor, "image_std", None) or image_processor.image_std
    image_mean = torch.tensor(mean_values, dtype=torch.float32, device=device)[
        None, :, None, None
    ]
    image_std = torch.tensor(std_values, dtype=torch.float32, device=device)[None, :, None, None]

    indices = torch.arange(RULES, dtype=torch.int64)
    birth_indices = indices % CHART
    survival_indices = indices // CHART
    birth_masks = birth_indices ^ (birth_indices >> 1)
    survival_masks = survival_indices ^ (survival_indices >> 1)
    bit_positions = torch.arange(9, dtype=torch.int64)
    birth_lut = ((birth_masks[:, None] >> bit_positions) & 1).to(torch.uint8)
    survival_lut = ((survival_masks[:, None] >> bit_positions) & 1).to(torch.uint8)

    initial = (
        torch.tensor(list(soup(LATTICE, LATTICE, SEED, DENSITY_PERCENT)), dtype=torch.uint8)
        .view(LATTICE, LATTICE)
        .bool()
        .to(device)
    )
    steps = capture_steps()
    capture = set(steps)
    last_step = steps[-1]
    embeddings = torch.empty((RULES, EMBED_DIM), dtype=torch.float16, device=device)

    simulation_seconds = 0.0
    embedding_seconds = 0.0
    for start in range(0, RULES, sim_batch):
        end = min(start + sim_batch, RULES)
        batch = end - start
        sim_started = time.perf_counter()
        state = initial.unsqueeze(0).expand(batch, LATTICE, LATTICE).contiguous()
        birth = birth_lut[start:end].to(device)
        survival = survival_lut[start:end].to(device)
        frames: list[object] = []
        for step in range(1, last_step + 1):
            neighbours = _neighbour_count(state)
            flat = neighbours.reshape(batch, -1).to(torch.int64)
            next_survive = torch.gather(survival, 1, flat)
            next_born = torch.gather(birth, 1, flat)
            state = torch.where(state.reshape(batch, -1), next_survive, next_born).bool()
            state = state.view(batch, LATTICE, LATTICE)
            if step in capture:
                frames.append(state)
        simulation_seconds += time.perf_counter() - sim_started

        embed_started = time.perf_counter()
        with torch.inference_mode():
            for offset in range(0, batch, clip_batch):
                sub_frames = [
                    frame[offset : offset + clip_batch] for frame in frames
                ]
                sub_batch = len(sub_frames[0])
                grid = _filmstrip_grid(sub_frames, sub_batch)
                rgb = grid.repeat(1, 3, 1, 1)
                resized = torch.nn.functional.interpolate(
                    rgb, size=(224, 224), mode="bilinear", align_corners=False
                )
                chunk = (resized - image_mean) / image_std
                with torch.autocast(device_type="cuda", dtype=torch.float16):
                    image_output = model.get_image_features(pixel_values=chunk)
                features = (
                    image_output.pooler_output
                    if hasattr(image_output, "pooler_output")
                    else image_output
                ).float()
                features = features / features.norm(dim=-1, keepdim=True).clamp_min(1e-8)
                embeddings[start + offset : start + offset + len(features)] = features.to(
                    torch.float16
                )
        embedding_seconds += time.perf_counter() - embed_started

    reduction_started = time.perf_counter()
    mean = torch.zeros(EMBED_DIM, dtype=torch.float32, device=device)
    for start in range(0, RULES, sim_batch):
        mean += embeddings[start : start + sim_batch].float().sum(dim=0)
    mean /= RULES
    covariance = torch.zeros((EMBED_DIM, EMBED_DIM), dtype=torch.float32, device=device)
    for start in range(0, RULES, sim_batch):
        centered = embeddings[start : start + sim_batch].float() - mean
        covariance += centered.T @ centered
    covariance /= RULES
    eigenvalues, eigenvectors = torch.linalg.eigh(covariance.cpu().double())
    eigenvalues = eigenvalues.flip(0)
    eigenvectors = eigenvectors.flip(1)[:, :COMPACT_DIMS]
    for column in range(COMPACT_DIMS):
        vector = eigenvectors[:, column]
        pivot = vector[vector.abs().argmax()]
        if pivot < 0:
            eigenvectors[:, column] = -vector
    basis = eigenvectors.to(device=device, dtype=torch.float32)
    embed2d = torch.empty((RULES, 2), dtype=torch.float16, device=device)
    vectors = torch.empty((RULES, COMPACT_DIMS), dtype=torch.float16, device=device)
    with torch.inference_mode():
        for start in range(0, RULES, sim_batch):
            end = min(start + sim_batch, RULES)
            centered = embeddings[start:end].float() - mean
            embed2d[start:end] = (centered @ basis[:, :2]).to(torch.float16)
            compact = centered @ basis
            compact = compact / compact.norm(dim=-1, keepdim=True).clamp_min(1e-8)
            vectors[start:end] = compact.to(torch.float16)
    denominator = float(eigenvalues.sum().clamp_min(1e-12))
    explained = [float(value) / denominator for value in eigenvalues[:COMPACT_DIMS].tolist()]
    reduction_seconds = time.perf_counter() - reduction_started

    prompt_started = time.perf_counter()
    prompt_results: list[dict[str, object]] = []
    with torch.inference_mode():
        inputs = processor(text=list(PROMPTS), return_tensors="pt", padding=True, truncation=True)
        inputs = {key: value.to(device) for key, value in inputs.items()}
        with torch.autocast(device_type="cuda", dtype=torch.float16):
            text_output = model.get_text_features(**inputs)
        text_features = (
            text_output.pooler_output
            if hasattr(text_output, "pooler_output")
            else text_output
        ).float()
        text_features = text_features / text_features.norm(dim=-1, keepdim=True).clamp_min(1e-8)
        for text, vector in zip(PROMPTS, text_features, strict=True):
            similarity = embeddings @ vector.to(torch.float16)
            values, indices_top = torch.topk(similarity.float(), TOP_K)
            prompt_results.append(
                {
                    "text": text,
                    "results": [
                        {
                            "index": int(index),
                            "rule": chart_rule(int(index)),
                            "similarity": round(float(value), 4),
                        }
                        for value, index in zip(values.tolist(), indices_top.tolist(), strict=True)
                    ],
                }
            )
    prompt_seconds = time.perf_counter() - prompt_started

    write_started = time.perf_counter()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    embed2d_record = _write_tensor(out / "embed2d.bin", embed2d, RULES, 2)
    vectors_record = _write_tensor(out / "vectors.bin", vectors, RULES, COMPACT_DIMS)
    embed2d_record["min"] = [float(embed2d[:, column].float().min()) for column in range(2)]
    embed2d_record["max"] = [float(embed2d[:, column].float().max()) for column in range(2)]
    prompt_payload = {"model": MODEL_ID, "top_k": TOP_K, "prompts": prompt_results}
    prompt_bytes = (json.dumps(prompt_payload, indent=1, sort_keys=True) + "\n").encode("utf-8")
    (out / "prompts.json").write_bytes(prompt_bytes)
    prompt_record = {
        "path": "prompts.json",
        "sha256": _sha256(prompt_bytes),
        "bytes": len(prompt_bytes),
        "prompts": len(PROMPTS),
        "top_k": TOP_K,
    }
    write_seconds = time.perf_counter() - write_started

    properties = torch.cuda.get_device_properties(device)
    manifest: dict[str, object] = {
        "schema": 1,
        "kind": "embeddings",
        "version": VERSION,
        "pipeline_version": "0.1.0",
        "git_sha": _git_sha(),
        "model": {
            "name": MODEL_ID,
            "revision": MODEL_REVISION,
            "license": MODEL_LICENSE,
            "embedding_dim": EMBED_DIM,
            "text_encoder": "same model, used only by the job",
        },
        "seed": SEED,
        "filmstrip": {
            "lattice": [LATTICE, LATTICE],
            "density_percent": DENSITY_PERCENT,
            "warm": WARM,
            "cadence": CADENCE,
            "frames": FRAMES,
            "capture_steps": list(steps),
            "grid": [FILMSTRIP_ROWS, FILMSTRIP_COLUMNS],
            "cell_value": 1,
            "background_value": 0,
        },
        "order": "row-major chart order: y = survival_index (Gray), x = birth_index (Gray); index = y * 512 + x",
        "rules": RULES,
        "reduction": {
            "method": "PCA on L2-normalised 512-d embeddings",
            "embed2d_dims": 2,
            "compact_dims": COMPACT_DIMS,
            "compact_normalised": True,
            "explained_variance_ratio": [round(value, 6) for value in explained],
        },
        "files": {
            "embed2d": embed2d_record,
            "vectors": vectors_record,
            "prompts": prompt_record,
        },
        "gpu": {
            "name": properties.name,
            "memory_mib": round(properties.total_memory / (1024 * 1024), 1),
            "cuda": torch.version.cuda,
        },
        "toolchain": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": _transformers_version(),
            "numpy": _numpy_version(),
        },
        "cost": {
            "model_load_seconds": round(model_load_seconds, 3),
            "simulation_seconds": round(simulation_seconds, 3),
            "embedding_seconds": round(embedding_seconds, 3),
            "reduction_seconds": round(reduction_seconds, 3),
            "prompt_seconds": round(prompt_seconds, 3),
            "write_seconds": round(write_seconds, 3),
            "total_seconds": round(time.perf_counter() - started, 3),
            "rules": RULES,
        },
    }
    (out / "manifest.json").write_bytes(
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )
    return manifest


def _transformers_version() -> str:
    import transformers

    return transformers.__version__


def _numpy_version() -> str:
    try:
        import numpy

        return numpy.__version__
    except ImportError:
        return "not installed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the full GPU embedding job (#222)")
    parser.add_argument("--out", default="products/embeddings", help="output directory")
    parser.add_argument("--sim-batch", type=int, default=2048)
    parser.add_argument("--clip-batch", type=int, default=512)
    args = parser.parse_args(argv)
    manifest = run_job(args.out, sim_batch=args.sim_batch, clip_batch=args.clip_batch)
    print(Path(args.out) / "manifest.json")
    print(f"total {manifest['cost']['total_seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
