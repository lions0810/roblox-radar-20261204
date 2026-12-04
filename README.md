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

Fitted on the competition's 12 practice snapshots by grid-searching a small
hand-shaped score against the official checker (total checker score 6.88 / 13
on the practice set, including 1.0 on the sponsor example and on all three
no-breakout practice snapshots):

- `0.8 * log(last-3-day mean visits + 5)` — current level
- `0.5 * log-growth` of the second half vs first half of the 14-day daily
  series (capped) — momentum
- `10.0 * favorites / visits` — staying power
- `-0.5 * log(recent spike)` where the spike is `max(last 3 days) / median(previous days)`
  — one-day spikes fade in the practice data, so they are demoted
- `+0.8` launch bonus when the game's first nonzero day falls in the last
  5 days of the window — genuine new launches would otherwise be buried
  by the spike term

Week kind is estimated from the mean log-growth of established games
(visits ≥ 25,000): negative platform drift means an empty list (in practice
those are exactly the no-breakout weeks); otherwise the list length is
3 (drift < 0.08), 5 (< 0.15), or 10. Output is deterministic: same input,
same bytes.

## Run

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```
