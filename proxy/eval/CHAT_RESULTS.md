# Sarovi chat model comparison

20 portfolio questions: 10 English, 10 Persian. Each uses the same local retrieval and system instructions as `/chat`. A pass means the answer contains the expected named entity or technology; this is a narrow factual check, not a full quality grade. Timing is measured on this development machine against Sarovi, not on the VPS.

| Model                        | Named fact checks | Median first token | Median total | Errors |
| ---------------------------- | ----------------: | -----------------: | -----------: | -----: |
| `openai/gpt-6-luna`          |             16/20 |              1.65s |        2.12s |      0 |
| `anthropic/claude-haiku-5.5` |              9/20 |              5.09s |        5.15s |      8 |
| `google/gemini-3.7-flash`    |             17/20 |              2.08s |        2.89s |      0 |

The check counts only exact names. Persian transliterations may be scored as misses. Full answer text and API credentials were not saved.
