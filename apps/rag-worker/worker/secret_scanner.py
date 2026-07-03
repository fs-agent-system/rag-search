SECRET_MARKERS = ("password=", "api_key=", "secret=", "private_key")


def looks_secret(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in SECRET_MARKERS)
