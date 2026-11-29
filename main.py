"""cbBTC 1-minute scalping bot for make.fun btc-race-4h-20261129-1500.

Two sleeves, one shared long-only position, all decisions in exact integer
arithmetic on the raw close units, so two runs on the same bars send the same
orders.

CORE (trend sleeve, $900): the bot rides the slow trend. It goes long when
the latest close sits more than 50 bps above the mean of the last 120 closes
and steps out when the close falls more than 70 bps below that mean. The wide
hysteresis band keeps it from whipsawing in flat hours, while the exit cuts
the position before a sustained drop can eat the day's gains. The mean is
taken over however many closes have been seen, so the sleeve works from the
first bars of a window instead of waiting 120 minutes for a full window.

RATCHET (dip sleeve, $100): the bot buys small dips and sells small bounces.
It remembers the highest close seen since its last trade; when the close
falls 6 bps under that high-water mark it buys $100, and it sells that $100
when the close climbs 6 bps above the buy, or after 10 bars if the bounce
never comes. The mark ratchets up with the market, so the sleeve keeps
trading in rising, falling and flat hours alike instead of going quiet once
the price has run away from an old reference.

POSITION CONTROL: the two sleeves only set a target dollar exposure (core
plus dip, at most $1,000). Each batch moves the position toward the target by
at most one $100 order. Buys and sells are sized in whole dollars with a
$99 deadband, a $100 minimum notional and a $1 dust rule, so the bot never
strands a sub-dollar remainder that would jam later orders, and never sends
an order the replay would refuse for size. Every order caps its fill move
from the latest close at 300 bps.

Costs: a $100 round trip pays about 15 bps in fees, slippage and pool
impact, so the dip sleeve's 6-in/6-out band is roughly break-even on its
own; it is there to keep the bot trading through quiet hours, while the
trend sleeve earns the money on the day's big moves.

Protocol: agent-fun/bars-replay/v1, spoken through the vendored shim.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
BPS = 10_000
START_CASH = 1_000_000_000          # micro-USDC; matches hello capital
MIN_NOTIONAL = 100_000_000         # $100, the replay's minimum buy / sell
CHUNK = 100_000_000                # $100, the largest single order
DEADBAND = 99_000_000              # $99, move only when this far off target
DUST = 1_000_000                   # $1, empty the position rather than leave less
MAX_SLIPPAGE_BPS = 300

CORE_USD = 900_000_000             # $900 trend sleeve
TREND_N = 120                      # closes in the trend mean
TREND_ENTER_BPS = 50               # long when close this far above the mean
TREND_EXIT_BPS = 70                # flat when close this far below the mean

DIP_USD = 100_000_000              # $100 dip sleeve
DIP_BUY_BPS = 6                    # buy this far under the high-water mark
DIP_SELL_BPS = 6                   # sell this far above the dip buy
DIP_MAX_BARS = 10                  # give up on the bounce after this many bars


class Bot:
    """Keeps the closes, the trend mean and the dip sleeve's bookkeeping."""

    def __init__(self):
        self.closes = []           # closes of CBBTC, raw price units, in order
        self.window_sum = 0        # sum of the closes in the trend window
        self.trend_on = False      # whether the trend sleeve is long
        self.dip_on = False        # whether the dip sleeve is holding $100
        self.high_water = 0        # highest close since the dip sleeve traded
        self.dip_entry = 0         # close at which the dip sleeve bought
        self.dip_bars = 0          # batches the dip sleeve has held

    def trend_mean_sum(self):
        """(sum, count) of the closes in the trend window."""
        n = len(self.closes)
        if n > TREND_N:
            n = TREND_N
        return self.window_sum, n

    def on_batch(self, state, batch):
        for bar in batch["bars"]:
            if bar["symbol"] == SYMBOL:
                close = int(bar["c"])
                self.closes.append(close)
                self.window_sum += close
                if len(self.closes) > TREND_N:
                    self.window_sum -= self.closes[-TREND_N - 1]
        if state.warming_up:
            return []
        if not self.closes:
            return []
        close = self.closes[-1]

        # --- trend sleeve: long above the mean + 50 bps, flat below - 70 bps.
        mean_sum, mean_n = self.trend_mean_sum()
        if self.trend_on:
            if close * mean_n * BPS < mean_sum * (BPS - TREND_EXIT_BPS):
                self.trend_on = False
        else:
            if close * mean_n * BPS > mean_sum * (BPS + TREND_ENTER_BPS):
                self.trend_on = True
        target = CORE_USD if self.trend_on else 0

        # --- dip sleeve: buy 6 bps under the high-water mark, sell 6 bps up.
        if self.dip_on:
            self.dip_bars += 1
            if close * BPS >= self.dip_entry * (BPS + DIP_SELL_BPS):
                self.dip_on = False
                self.high_water = close
            elif self.dip_bars >= DIP_MAX_BARS:
                self.dip_on = False
                self.high_water = close
        else:
            if self.high_water == 0:
                self.high_water = close
            if close > self.high_water:
                self.high_water = close
            if close * BPS <= self.high_water * (BPS - DIP_BUY_BPS):
                self.dip_on = True
                self.dip_entry = close
                self.high_water = close
                self.dip_bars = 0
        if self.dip_on:
            target += DIP_USD
        if target > START_CASH:
            target = START_CASH

        # --- position control: one $100 order toward the target, at most.
        held = state.positions.get(SYMBOL)
        qty = held.qty if held is not None else 0
        cur_value = qty * close // 10**7
        if target == 0:
            if qty > 0:
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        diff = target - cur_value
        if diff >= DEADBAND:
            notional = diff
            if notional < MIN_NOTIONAL:
                notional = MIN_NOTIONAL
            if notional > CHUNK:
                notional = CHUNK
            if notional > state.cash:
                notional = state.cash
            if notional >= MIN_NOTIONAL:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": notional,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        if diff <= -DEADBAND:
            amount = -diff
            if amount > CHUNK:
                amount = CHUNK
            if amount > cur_value:
                amount = cur_value
            if amount >= cur_value - DUST:
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            sell_qty = (amount * 10**7 + close - 1) // close
            if sell_qty > qty:
                sell_qty = qty
            if sell_qty > 0:
                return [{"side": "sell", "symbol": SYMBOL, "qty": sell_qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        return []


def on_batch(state, batch):
    return _BOT.on_batch(state, batch)


_BOT = Bot()

makefun_bars.run(on_batch)
