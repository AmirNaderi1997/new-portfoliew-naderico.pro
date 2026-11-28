"""Model evaluation for the Generative Art proxy.

Sends the 20 eval prompts to each candidate model, records:
- valid JSON rate
- schema pass rate (Pydantic ArtParams)
- mean / p95 latency
- cost estimate
- palette harmony score (heuristic)

Usage:
    cd proxy && python -m eval.run_eval
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path

import httpx

# Allow importing from the proxy package
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.director import SYSTEM_PROMPT, build_user_input, extract_json_object, DirectorError
from app.schemas import ArtParams
from pydantic import ValidationError

EVAL_DIR = Path(__file__).resolve().parent
PROMPTS_FILE = EVAL_DIR / "prompts.json"

MODELS = [
    "anthropic/claude-haiku-5.5",
    "openai/gpt-6-luna",
    "deepseek/deepseek-v4-flash-0731",
    "qwen/qwen3.8-flash",
    "anthropic/claude-sonnet-5.5",
    "google/gemini-3.7-flash",
    "z-ai/glm-5.3-flash",
    "openai/gpt-5.6-luna",
]

PRICING = {
    "anthropic/claude-haiku-5.5":      (0.10, 0.50),
    "openai/gpt-6-luna":               (0.10, 0.50),
    "deepseek/deepseek-v4-flash-0731": (0.016, 0.64),
    "qwen/qwen3.8-flash":             (0.15, 0.47),
    "anthropic/claude-sonnet-5.5":     (2.00, 10.00),
    "google/gemini-3.7-flash":        (0.75, 3.75),
    "z-ai/glm-5.3-flash":             (0.035, 0.90),
    "openai/gpt-5.6-luna":            (0.20, 1.20),
}


def call_sarovi(client: httpx.Client, api_key: str, base_url: str, model: str,
                prompt_text: str, lang: str) -> dict:
    """Call Sarovi and return {text, latency_ms, error?}."""
    user_input = build_user_input(prompt_text, lang)
    payload = {
        "model": model,
        "instructions": SYSTEM_PROMPT,
        "input": user_input,
        "max_output_tokens": 900,
    }
    headers = {"Authorization": f"Bearer {api_key}"}
    t0 = time.monotonic()
    try:
        resp = client.post(f"{base_url}/responses", json=payload, headers=headers, timeout=60)
        latency = (time.monotonic() - t0) * 1000
        if resp.status_code != 200:
            return {"text": "", "latency_ms": latency, "error": f"HTTP {resp.status_code}"}
        data = resp.json()
        text = _extract_text(data)
        return {"text": text, "latency_ms": latency}
    except Exception as exc:
        latency = (time.monotonic() - t0) * 1000
        return {"text": "", "latency_ms": latency, "error": str(exc)}


def _extract_text(data: dict) -> str:
    direct = data.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    parts = []
    for output in data.get("output") or []:
        if not isinstance(output, dict):
            continue
        for content in output.get("content") or []:
            if isinstance(content, dict) and content.get("type") == "output_text":
                text = content.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
    return "\n".join(parts)


def validate_result(text: str) -> tuple[bool, bool, ArtParams | None]:
    """Returns (valid_json, schema_pass, params)."""
    if not text:
        return False, False, None
    try:
        obj = extract_json_object(text)
    except DirectorError:
        return False, False, None
    try:
        params = ArtParams.model_validate(obj)
        return True, True, params
    except ValidationError:
        return True, False, None


def palette_harmony(palette: list[str]) -> float:
    """Simple heuristic: score 0-1 for palette diversity and coherence."""
    if len(palette) < 3:
        return 0.0
    rgbs = []
    for c in palette:
        r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
        rgbs.append((r, g, b))
    # Diversity: average pairwise distance (normalized)
    dists = []
    for i in range(len(rgbs)):
        for j in range(i + 1, len(rgbs)):
            d = sum((a - b) ** 2 for a, b in zip(rgbs[i], rgbs[j])) ** 0.5
            dists.append(d)
    avg_dist = statistics.mean(dists) if dists else 0
    diversity = min(avg_dist / 300, 1.0)
    # Penalize all-similar or all-different extremes
    if avg_dist < 30:
        diversity *= 0.3
    return round(diversity, 3)


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    inp_rate, out_rate = PRICING.get(model, (0, 0))
    return (input_tokens * inp_rate + output_tokens * out_rate) / 1_000_000


def run():
    api_key = os.environ.get("SAROVI_API_KEY") or ""
    if not api_key:
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("SAROVI_API_KEY="):
                    api_key = line.split("=", 1)[1].strip()
    if not api_key:
        print("ERROR: SAROVI_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    base_url = os.environ.get("SAROVI_BASE_URL", "https://api.sarovi.ir/v1").rstrip("/")
    prompts = json.loads(PROMPTS_FILE.read_text())

    results: dict[str, dict] = {}
    client = httpx.Client()

    for model in MODELS:
        print(f"\n{'='*60}")
        print(f"Model: {model}")
        print(f"{'='*60}")

        model_results = {
            "model": model,
            "prompts": [],
            "valid_json": 0,
            "schema_pass": 0,
            "latencies": [],
            "harmony_scores": [],
            "errors": 0,
            "total": len(prompts),
        }

        for p in prompts:
            print(f"  [{p['id']}] {p['text'][:40]}...", end=" ", flush=True)
            result = call_sarovi(client, api_key, base_url, model, p["text"], p["lang"])

            valid_json, schema_pass, params = validate_result(result["text"])
            harmony = 0.0
            if params:
                harmony = palette_harmony(params.palette)

            entry = {
                "prompt_id": p["id"],
                "latency_ms": round(result["latency_ms"], 1),
                "valid_json": valid_json,
                "schema_pass": schema_pass,
                "harmony": harmony,
                "error": result.get("error"),
            }
            if params:
                entry["art"] = params.model_dump()

            model_results["prompts"].append(entry)
            model_results["latencies"].append(result["latency_ms"])
            if valid_json:
                model_results["valid_json"] += 1
            if schema_pass:
                model_results["schema_pass"] += 1
            if harmony > 0:
                model_results["harmony_scores"].append(harmony)
            if result.get("error"):
                model_results["errors"] += 1

            status = "OK" if schema_pass else ("JSON" if valid_json else "FAIL")
            print(f"{status} {result['latency_ms']:.0f}ms h={harmony:.2f}")

            time.sleep(0.5)

        # Summary
        lats = model_results["latencies"]
        model_results["summary"] = {
            "valid_json_rate": model_results["valid_json"] / model_results["total"],
            "schema_pass_rate": model_results["schema_pass"] / model_results["total"],
            "mean_latency_ms": round(statistics.mean(lats), 1) if lats else 0,
            "p95_latency_ms": round(sorted(lats)[int(len(lats) * 0.95)] if lats else 0, 1),
            "mean_harmony": round(statistics.mean(model_results["harmony_scores"]), 3) if model_results["harmony_scores"] else 0,
            "cost_per_call_usd": estimate_cost(model, 500, 400),
        }
        results[model] = model_results
        print(f"\n  Summary: JSON={model_results['summary']['valid_json_rate']:.0%} "
              f"Schema={model_results['summary']['schema_pass_rate']:.0%} "
              f"Latency={model_results['summary']['mean_latency_ms']:.0f}ms "
              f"Harmony={model_results['summary']['mean_harmony']:.3f}")

    # Save results
    out_path = EVAL_DIR / "results.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\nResults saved to {out_path}")

    # Print ranking table
    print(f"\n{'Model':<45} {'JSON%':>6} {'Schema%':>8} {'Latency':>8} {'P95':>8} {'Harmony':>8} {'$/call':>8}")
    print("-" * 95)
    ranked = sorted(results.values(), key=lambda r: (
        -r["summary"]["schema_pass_rate"],
        -r["summary"]["mean_harmony"],
        r["summary"]["mean_latency_ms"],
    ))
    for r in ranked:
        s = r["summary"]
        print(f"{r['model']:<45} {s['valid_json_rate']:>5.0%} {s['schema_pass_rate']:>7.0%} "
              f"{s['mean_latency_ms']:>7.0f}ms {s['p95_latency_ms']:>7.0f}ms "
              f"{s['mean_harmony']:>7.3f} {s['cost_per_call_usd']:>7.5f}")

    client.close()


if __name__ == "__main__":
    run()
