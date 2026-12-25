"""Parts of LARIS a business may switch off. Off = its screens are hidden (web and desktop read `hidden_screens` from /api/me) and changes there are
refused. Reading stays open, so nothing is lost and the home page's figures keep working. Quotes, customers and the catalogue cannot be switched off.
This is a tidiness choice, not a permission: who may do what is still the roles' job."""

# key: (screen ids of the web and desktop apps, API path prefixes whose writes are refused)
FEATURES = {
    "enquiries": (("inbox",), ("/api/inbox", "/api/enquiries")),
    "jobs": (("jobs", "track", "route"), ("/api/jobs", "/api/track", "/api/route")),
    "bookings": (("capacity", "machines", "booking"), ("/api/capacity", "/api/booking")),
    "readiness": (("readiness", "government", "esg"), ("/api/gov", "/api/esg", "/api/insights/readiness")),
    "finance": (("receivables", "revenue", "reports", "performance", "cashflow", "profit", "recurring"),
                ("/api/receivables", "/api/revenue", "/api/reports", "/api/cashflow", "/api/recurring", "/api/expenses")),
    "suppliers": (("suppliers", "ask", "products", "buying", "contracts", "alerts", "outdated", "purchases", "bills"),
                  ("/api/suppliers", "/api/rfq", "/api/products", "/api/purchases", "/api/contracts", "/api/offers", "/api/reorder-requests", "/api/bills")),
    "stock": (("stock", "forecast"), ("/api/stock",)),
    "print3d": (("stl", "print3d"), ("/api/print3d",)),
    "assistant": (("assistant",), ("/api/assistant",)),
}


def hidden_screens(off) -> list[str]:
    return sorted({s for k in off if k in FEATURES for s in FEATURES[k][0]})


def blocked(path: str, off) -> bool:
    return any(path == p or path.startswith(p + "/") for k in off if k in FEATURES for p in FEATURES[k][1])
