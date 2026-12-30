# Circuit

A font-native linear Boolean circuit. Type a standalone gate using uppercase gate names and literal ASCII operands:

- `AND(1,0)` → 0
- `OR(0,1)` → 1
- `XOR(1,1)` → 0
- `NAND(1,1)` → 0
- `NOR(0,0)` → 1
- `XNOR(1,1)` → 1
- `NOT(0)` → 1

A logic-gate diagram replaces the typed invocation via GSUB; every input and output pin is labelled with its binary value. Solid teal lines carry 1 (high), while dashed grey lines carry 0 (low). Gate outlines, inversion bubbles, and small gate labels distinguish all the operations. Pin numbers and broken/solid wires also survive monochrome rendering.

## Compose gates

`AND(1,0)>NOT()>OR(1)` evaluates to 0 → 1 → 1. The preceding output serves as the upper pin of the next binary gate; the explicit argument serves as the lower pin. `>NOT()` simply inverts the preceding output.

Internally a standalone lookup selects one of 26 finite truth-table glyphs. Each resulting glyph belongs to a binary state class. The next contextual lookup matches an immediately adjacent leading greater-than glyph after a state-class member, and dispatches to the stage's own gate ligature. That ligature, representing the resulting binary state, can immediately become the state for subsequent stages. It is not a dictionary of complete strings; the same two transition classes work across every chain length within a shaping run, subject to engine limits.

The experiment is intentionally a small linear circuit language: it does not support branches, feedback, named variables, nested expressions, lowercase calls, internal spaces, or propagation across independent shaping runs. A malformed call or stage is left literal; completed valid preceding stages can still render. The user's input text is unchanged and switching contextual alternates off restores every original character.

![Circuit proof (1280 × 720)](proof.png)

## Build/test

```bash
python src/build_all.py --only circuit
python -m unittest discover -s tests -p test_circuit.py
python experiments/circuit/build_circuit.py --out fonts-ttf/SmartOT-Circuit.ttf --proof experiments/circuit/proof.png
```

Tests evaluate all 26 truth-table cases, all possible transitions for every starting gate, 500 randomized chains up to 36 stages, source cluster positions and raw-text fallback. WOFF2 is round-tripped, and native FreeType/RAQM tests independently inspect the actual output pins' binary colours for every gate (plus monochrome fallback).
