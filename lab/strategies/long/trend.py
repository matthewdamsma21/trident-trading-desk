"""Own it while the price is above its 200-day average, otherwise hold cash."""

DAYS = 200


def signal(prices):
    average = prices["Close"].rolling(DAYS).mean()
    return (prices["Close"] > average).astype(float)
