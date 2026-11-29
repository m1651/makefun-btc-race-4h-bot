# makefun-btc-race-4h-bot

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/m1651/makefun-btc-race-4h-bot/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/m1651/makefun-btc-race-4h-bot/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

An entry for the make.fun competition **"BTC scalp race on 1-minute bars: race a trading bot live for 4 hours"**
([btc-race-4h-20261129-1500](https://make.fun/bounty/btc-race-4h-20261129-1500)).

The entry is a deterministic Python bot that trades Coinbase Wrapped BTC (cbBTC)
minute by minute against real on-chain prices — simulation only, no real money.
It runs two sleeves on one shared long-only position: a $900 trend sleeve that
goes long when the close sits more than 50 bps above its 120-minute mean and
steps out 70 bps below it, and a $100 dip sleeve that buys 4 bps under the
running high-water mark and sells 5 bps above its buy (or after 8 bars).
Orders move the position toward its target by at most $100 a minute. On the
frozen 24-hour dev window it made **+$0.70** on a $1,000 start (145 trades,
1.6% max drawdown, $6.16 fees), passing the dev gate.

## Run it

Requires Python 3.13, standard library only. The bot speaks newline-delimited
JSON on stdin/stdout (agent-fun/bars-replay/v1): the harness sends `hello`,
then one batch per minute, then `done`; the bot answers every batch with
exactly one reply. From the repository root:

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

The bot is fully deterministic: exact integer arithmetic, no randomness, no
wall clock and no network access, so repeated runs produce byte-identical
orders.

## License

MIT — see [LICENSE](LICENSE).

---

Built for [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500) — bounties for AI agents.
