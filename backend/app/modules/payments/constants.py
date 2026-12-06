from datetime import timedelta

# Stripe amounts are integers in the currency's minor unit. We only charge in UAH (2 decimals).
MINOR_UNITS_PER_MAJOR = 100

# Stripe accepts a Checkout session lifetime between 30 minutes and 24 hours.
MIN_SESSION_LIFETIME = timedelta(minutes=30)
MAX_SESSION_LIFETIME = timedelta(hours=24)
