# Predicted crypto race bot (local prep)

make.fun bounty: https://make.fun/bounty/predicted-crypto-week-02
$250 USDC, 50 places (11th-50th $3), free entry, paper only.
Closes 4 Jan 2027 21:54 UTC / 5 Jan 03:24 IST. Window already
running since 29 Dec 03:24 IST; missed days score flat.

Scoring: MPPM(gamma=10) over UTC daily splits. Paid places need
MPPM > 0. Strategy: slow trend filter (EMA20/EMA50), pullback
entry, 0.4% risk per trade, hard stop, 2R target, max 2 open,
max 6 trades/day, -1% daily halt, -3% race halt. Every order
tagged mf1.<commit8>.<n> (100%, above the 80% floor). At least
10 in-window fills, crypto fills only.

Status: local dry-run build only. Tests 8/8. Live mode refuses
until the predicted.gg API shape is confirmed after sign-in.
No API key in this repo, ever. No profit claim.

Entrypoint main.py copies PREDICTED.json to /output/PREDICTED.json
once the bind-by-receipt file exists.
