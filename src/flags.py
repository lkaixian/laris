"""JS-SEZ 2.0 module switches. A module that is off answers 404 on its routes and its screens are hidden (GET /api/jssez/flags tells the web app).
Modules that already ran before the switches existed (CHATCHECK, VERIFY, COHORT) stay ON unless JSSEZ_<NAME>=0, so no installation loses a feature;
new modules (OPPORTUNITIES, FINPACK, CROSSBORDER_GUIDE, CROSSBORDER_SHIPPING) stay OFF unless JSSEZ_<NAME>=1, like FREE_TIER."""
import os

from fastapi import Depends

from .errors import ApiError

OLD = ("CHATCHECK", "VERIFY", "COHORT")
NEW = ("OPPORTUNITIES", "FINPACK", "CROSSBORDER_GUIDE", "CROSSBORDER_SHIPPING")


def on(name: str) -> bool:
    v = os.environ.get(f"JSSEZ_{name}")
    return v != "0" if name in OLD else v == "1"


def all_flags() -> dict[str, bool]:
    return {n.lower(): on(n) for n in OLD + NEW}


def need(name: str):
    """A route dependency: 404 while the module is off."""
    def check():
        if not on(name):
            raise ApiError(404, "not_found", "not found")
    return Depends(check)
