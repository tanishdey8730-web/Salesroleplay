# PROMPT FLOW

How a system prompt is assembled for every turn. The design goal is
**modularity** — each block is a small, testable unit composed by
`prompt_service`, so you can explain and tweak any single piece live.

## Prompt building blocks

```
build_mode_system_prompt(mode, persona, difficulty, memory_digest)
│
├─ mode == "customer"  → build_roleplay_system_prompt():
│     [1] global_rules.txt        ← rules for ALL modes (no fact invention, use history)
│     [2] roleplay_system.txt     ← "you are the CUSTOMER, not an assistant"
│     [3] _persona_block(persona) ← identity from personas/*.json
│           └─ _industry_block()  ← industry intelligence (config/industries.json)
│     [4] _difficulty_block()     ← difficulty_policies.txt (objections, patience, closeability)
│     [5] memory_digest           ← summary of turns older than the window (optional)
│     [6] mode-switch note
│
├─ mode == "sales_coach"    → global_rules + sales_coach.txt (+ practice context)
├─ mode == "product_expert" → global_rules + product_expert.txt (safety caveats)
└─ mode == "interview_coach"→ global_rules + interview_coach.txt
```

## Intent routing (which mode?)

```
intent_service.detect_mode(message, history)
│
├─ heuristic_mode()  ← fast regex path ("coach me", "explain the product", "mock interview")
│        └─ hit? return immediately (0 tokens, 0 latency)
│
└─ miss? → LLM classify via prompts/intent_router.txt → JSON {mode}
           (falls back to "customer" on any failure)
```

Two-tier routing keeps the common case (staying in roleplay) free and fast,
and only spends an LLM call when the intent is genuinely ambiguous.

## Dynamic persona composition

The **same** persona JSON adapts to any industry without duplication:

```
persona_engine.compose_persona("skeptical", industry="Healthcare")
   = personas/skeptical.json
   + config/industries.json["Healthcare"]  (buyer language, pain points, objections)
   + merged common_objections (persona + industry)
```

`synthesize_persona(temperament, industry)` builds a brand-new persona at
runtime from a temperament archetype + industry profile — no JSON file needed.

## Scoring prompt

```
build_scoring_user_payload(persona, transcript)
   → scoring_system.txt demands STRICT JSON with dimensions:
     overall, empathy, product_knowledge, rapport_building, speaking_pace,
     objection_handling, closing, plus fillers/grammar/missed_opportunities
```

## Why this structure helps in the interview

- Every prompt is a **file on disk** → change wording without touching Python.
- Every block is a **named function** → point to exactly where behavior lives.
- Difficulty/industry/memory are **injected**, not hardcoded → easy to demo tweaks.
