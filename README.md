# Undervisited Radar

![Competition](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lions0810/roblox-radar-20261204/rank.svg)
![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lions0810/roblox-radar-20261204/reward.svg)

Entry for the make.fun competition **Undervisited Radar: Rank the Next Roblox Breakout**
(https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

## What it does

`main.py` (Python 3.13, standard library only) reads every `*.in` snapshot in
`MAKEFUN_INPUT_DIR` (default `/input`) and writes `<id>.out` files containing
`{"ranked": [...]}` to `MAKEFUN_OUTPUT_DIR` (default `/output`). Only games
with fewer than 25,000 visits are ranked, at most 10 of them, or an empty
list when the week looks dead.

## Model

Final model (v3): a snapshot-internal z-score blend of three components,
fitted on the competition's 12 practice snapshots (official checker total
8.146 / 13, including 1.0 on the sponsor example and on all three
no-breakout practice snapshots; leave-one-snapshot-out score 7.79):

- `3 * z(ridge breakout model)` — ridge regression (lambda 3) trained on all
  eligible practice games against the realised breakout label
- `1 * z(ridge log-gain model)` — ridge regression (lambda 1) against the
  realised log visit gain over the following 30 days
- `1 * z(hand-shaped score)` — level, growth, favorites share, spike and
  launch terms from the earlier hand-shaped model

Both ridge models use 24 features (17 base: log last-3-day mean, growth,
favorites/visits, spike ratios, launch timing, trend slopes, trimmed and
median levels, session length, log visits, required-rate ratio, acceleration,
age, plus 7 interactions). Fitted weights and standardisation parameters live
in `weights.json` (plain text data).

Key data findings behind the design: one-day spikes (10–20x jumps on the
last day) are fakes that fade, while real breakouts accelerate smoothly;
platform drift predicts how many breakouts a week contains.

Week kind is estimated from the mean log-growth of established games
(visits ≥ 25,000): negative platform drift means an empty list (in practice
those are exactly the no-breakout weeks); otherwise the list length is
3 (drift < 0.08), 2 (0.08–0.15, where the ensemble's top-2 precision is
highest), or 10. Output is deterministic: same input, same bytes.

## Run

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```
