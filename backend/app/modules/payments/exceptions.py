class PaymentProviderError(Exception):
    """Stripe rejected the request (invalid parameters, unknown object, ...)."""


class PaymentProviderUnavailableError(PaymentProviderError):
    """Stripe cannot be reached or is not configured; nothing was charged."""


class PaymentProviderNotConfiguredError(PaymentProviderUnavailableError):
    pass


class InvalidWebhookSignatureError(PaymentProviderError):
    """The webhook payload is malformed or was not signed by Stripe."""


class InvalidPaymentRequestError(PaymentProviderError):
    """The request was rejected locally, before reaching Stripe."""
