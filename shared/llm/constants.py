# Standard transient HTTP status codes across LLM providers (429, 500, 503, 504)
TRANSIENT_HTTP_STATUS_CODES: frozenset[int] = frozenset({429, 500, 503, 504})

# LLM client attempt budgets (total HTTP attempts: 1 initial + 1 retry on primary, 1 call on fallback = 3 calls max)
PRIMARY_MAX_ATTEMPTS: int = 2
FALLBACK_MAX_ATTEMPTS: int = 1
