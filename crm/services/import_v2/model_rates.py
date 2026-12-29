"""Global, Standard, short text. No paid cache writes. Verified 2026-12-29.

https://developers.openai.com/api/docs/pricing/
https://developers.openai.com/api/docs/models/gpt-5.4-mini
"""
# Milli-USD per million (uncached input, cached input, output incl. reasoning).
RATES = {
    "gpt-5.4-mini-2026-03-17": (750, 75, 4500),
    "gpt-6-luna": (100, 10, 500),
    "gpt-6.1-terra": (1000, 50, 5000),
    "gpt-6.2-sol": (2000, 100, 10000),
    "gpt-6.3-astra": (8000, 400, 40000),
}


def tariff(model):
    if model in RATES:
        return "GLOBAL_STANDARD_" + model + "_" + "_".join(map(str, RATES[model]))
    return None


def cost(model, inputs, outputs, cached=0):
    """Round a single charge up to whole micro-USD, never round down a reserve."""
    if model not in RATES or any(type(n) is not int or n < 0 for n in (inputs, outputs, cached)) or cached > inputs:
        raise ValueError("Unverified model usage")
    regular, read, generation = RATES[model]
    return ((inputs - cached)*regular + cached*read + outputs*generation + 999) // 1000
