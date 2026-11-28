"""Live Sarovi comparison for portfolio-grounded bilingual chat.

Run from the repo root: python3 proxy/eval/chat_eval.py. Reads proxy/.env, emits only
aggregate metrics to proxy/eval/CHAT_RESULTS.md. No key or full answer is logged.
"""
from __future__ import annotations

import asyncio
import json
import statistics
import time
from pathlib import Path

import httpx

from app.chat import ChatStore, build_instructions

ROOT = Path(__file__).resolve().parents[2]
MODELS = ["openai/gpt-6-luna", "anthropic/claude-haiku-5.5", "google/gemini-3.7-flash"]
QUESTIONS = [
    ("What is Amir's AI video editor called?", "AI Render"),
    ("Which job queue does Amir use in AI Render?", "Celery"),
    ("Which vector database extension is used in Amir's RAG Platform?", "pgvector"),
    ("What is Amir's Telegram VPN storefront called?", "OpenRoute"),
    ("Which sandbox provider does Amir's app builder use?", "Daytona"),
    ("Which video editor can receive an editable package from AI Render?", "Premiere"),
    ("What is the name of Amir's multi-node VPN panel?", "SSH Manager"),
    ("Which payment webhook provider does OpenRoute use?", "NOWPayments"),
    ("Which second factor does SSH Manager support?", "TOTP"),
    ("Which frontend framework powers Portfolew?", "React"),
    ("ویرایشگر ویدیویی امیر چه نام دارد؟", "AI Render"),
    ("صف کارهای AI Render با چه ابزاری پیاده شده است؟", "Celery"),
    ("افزونه دیتابیس برداری پلتفرم RAG امیر چیست؟", "pgvector"),
    ("فروشگاه تلگرامی VPN امیر چه نام دارد؟", "OpenRoute"),
    ("سازنده اپ امیر از کدام ارائه‌دهنده سندباکس استفاده می‌کند؟", "Daytona"),
    ("خروجی AI Render را در کدام ویرایشگر ویدیو می‌توان ویرایش کرد؟", "Premiere"),
    ("نام پنل VPN چندسروره امیر چیست؟", "SSH Manager"),
    ("OpenRoute از وب‌هوک کدام ارائه‌دهنده پرداخت استفاده می‌کند؟", "NOWPayments"),
    ("SSH Manager از چه نوع احراز هویت دومرحله‌ای پشتیبانی می‌کند؟", "TOTP"),
    ("رابط کاربری Portfolew با کدام فریم‌ورک ساخته شده است؟", "React"),
]


async def probe(client: httpx.AsyncClient, key: str, model: str, question: str,
                expected: str, store: ChatStore) -> tuple[bool, float, float, str]:
    context = store.search(question)
    start = time.perf_counter()
    first = None
    answer = ""
    try:
        async with client.stream("POST", "https://api.sarovi.ir/v1/responses",
                                 headers={"Authorization": f"Bearer {key}"},
                                 json={"model": model, "instructions": build_instructions(context),
                                       "input": [{"role": "user", "content": question}],
                                       "stream": True, "max_output_tokens": 900}) as response:
            if response.status_code != 200:
                return False, 0, time.perf_counter() - start, f"HTTP {response.status_code}"
            async for line in response.aiter_lines():
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                try:
                    data = json.loads(line[6:])
                except ValueError:
                    continue
                if data.get("type") == "response.output_text.delta":
                    if first is None:
                        first = time.perf_counter() - start
                    answer += data.get("delta", "")
        passed = expected.lower() in answer.lower()
        return passed, first or 0, time.perf_counter() - start, "ok"
    except httpx.HTTPError as exc:
        return False, 0, time.perf_counter() - start, type(exc).__name__


async def main() -> None:
    values = dict(line.split("=", 1) for line in (ROOT / "proxy/.env").read_text().splitlines()
                  if "=" in line and not line.startswith("#"))
    key = values.get("SAROVI_API_KEY", "")
    if not key:
        raise RuntimeError("SAROVI_API_KEY is not set")
    store = ChatStore(":memory:", [
        ("Resume EN", ROOT / "content/resume-en.md"),
        ("Resume FA", ROOT / "content/resume-fa.md"),
        ("Projects", ROOT / "src/content/projects.ts"),
        ("Skills", ROOT / "src/content/skills.ts"),
    ])
    results = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(90, read=90), trust_env=False) as client:
        for model in MODELS:
            rows = []
            # Conservative sequential requests avoid exhausting the shared account.
            for question, expected in QUESTIONS:
                rows.append(await probe(client, key, model, question, expected, store))
            results.append((model, rows))
            print(f"completed {model}: {len(rows)} questions")
    lines = ["# Sarovi chat model comparison", "", "20 portfolio questions: 10 English, 10 Persian. Each uses the same local retrieval and system instructions as `/chat`. A pass means the answer contains the expected named entity or technology; this is a narrow factual check, not a full quality grade. Timing is measured on this development machine against Sarovi, not on the VPS.", "", "| Model | Named fact checks | Median first token | Median total | Errors |", "|---|---:|---:|---:|---:|"]
    for model, rows in results:
        good = [row for row in rows if row[3] == "ok"]
        hits = sum(row[0] for row in rows)
        errors = len(rows) - len(good)
        first = statistics.median(row[1] for row in good) if good else 0
        total = statistics.median(row[2] for row in good) if good else 0
        lines.append(f"| `{model}` | {hits}/20 | {first:.2f}s | {total:.2f}s | {errors} |")
    lines += ["", "The check counts only exact names. Persian transliterations may be scored as misses. Full answer text and API credentials were not saved.", ""]
    (ROOT / "proxy/eval/CHAT_RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
