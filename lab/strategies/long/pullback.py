"""In an uptrend, buy after three down days and sell when the price recovers."""

TREND_DAYS = 200
DOWN_DAYS = 3
EXIT_DAYS = 5


def signal(prices):
    close = prices["Close"]
    uptrend = close > close.rolling(TREND_DAYS).mean()
    three_down = (close.diff() < 0).rolling(DOWN_DAYS).sum() == DOWN_DAYS
    recovered = close > close.rolling(EXIT_DAYS).mean()

    position = close * float("nan")  # blank means "keep yesterday's position"
    position[uptrend & three_down] = 1.0
    position[recovered] = 0.0
    return position.ffill().fillna(0.0)
