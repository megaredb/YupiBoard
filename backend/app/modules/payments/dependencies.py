from app.modules.payments.client import StripeClient, stripe_client


def get_stripe_client() -> StripeClient:
    return stripe_client
