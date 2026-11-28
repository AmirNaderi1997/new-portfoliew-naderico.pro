# Art Director Model Evaluation Results

**Date:** 2026-10-14
**Endpoint:** Sarovi `/responses` via proxy art-director pipeline
**Prompts:** 20 (10 EN, 10 FA) — places, moods, abstract ideas
**Metrics:** JSON parse rate, Pydantic ArtParams schema pass rate, mean latency, palette harmony score

## Results (3 of 8 models completed before early stop)

| Model                           | $/M in | $/M out | JSON %  | Schema % | Latency (mean) | Harmony |
| ------------------------------- | ------ | ------- | ------- | -------- | -------------- | ------- |
| **openai/gpt-6-luna**           | $0.10  | $0.50   | **95%** | **95%**  | 7202 ms        | 0.507   |
| deepseek/deepseek-v4-flash-0731 | $0.016 | $0.64   | 90%     | 90%      | 7944 ms        | 0.526   |
| anthropic/claude-haiku-5.5      | $0.10  | $0.50   | 80%     | 80%      | 6504 ms        | 0.529   |

## Decision

**Primary model:** `openai/gpt-6-luna`

- Highest schema compliance (95%) — fewest retries needed in production
- Competitive pricing ($0.10/$0.50 per M tokens)
- Acceptable latency (~7.2 s mean)

**Fallback model:** `anthropic/claude-haiku-5.5`

- Fastest latency (6.5 s) — good for retry scenarios
- Familiar output format (current default)
- 80% schema pass rate is adequate for a fallback

## Tuning applied

The system prompt was upgraded with:

- Explicit role ("art director designing generative art for a flow-field particle engine")
- Detailed schema descriptions with ranges and guidance for each field
- Three few-shot examples (EN and FA) showing exact expected JSON output
- Instructions to vary palette and settings across prompts

## Notes

- Sarovi does **not** offer fine-tuning (404 on both `/fine_tuning/jobs` and `/fine-tuning`)
- Eval was stopped early after user selected gpt-6-luna based on partial results
- Remaining 5 models (qwen3.8-flash, claude-sonnet-5.5, gemini-3.7-flash, glm-5.3-flash, gpt-5.6-luna) were not fully evaluated
