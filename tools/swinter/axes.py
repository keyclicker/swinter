"""Locations on the design axes, as the command line writes them."""

from __future__ import annotations

Location = dict[str, float]
"""Axis tag to user coordinate, ``{"wght": 700, "opsz": 14}``."""


def parse_location(text: str) -> Location:
    """Parse ``wght=550,opsz=20``; an empty string is no location.

    Raises:
        ValueError: Not ``axis=number`` pairs.
    """

    out: Location = {}
    for part in filter(None, text.split(",")):
        tag, sep, value = part.partition("=")
        try:
            out[tag.strip()] = float(value)
        except ValueError:
            sep = ""
        if not sep:
            raise ValueError(f"not a location: {text!r}, write wght=550")
    return out
