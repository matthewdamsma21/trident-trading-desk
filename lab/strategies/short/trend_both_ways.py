"""Own it above its 200-day average and short it below."""

DAYS = 200


def signal(prices):
    average = prices["Close"].rolling(DAYS).mean()
    position = (prices["Close"] > average) * 2.0 - 1.0
    return position.where(average.notna(), 0.0)
