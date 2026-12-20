"""Status bar messages that arrive together, as one line.

The bar shows one message at a time, so two that happen at once - Reset to
Defaults, and what the search now needs - are joined with a semicolon into a
single sentence: "Search parameters reset to their defaults; add at least one
search folder." Each message's closing full stop goes, and each after the first
starts in lower case, unless its first word is an abbreviation such as AI.
"""

from __future__ import annotations


def lowerFirst(text: str) -> str:
    if len(text) > 1 and text[0].isupper() and not text[1].isupper():
        return text[0].lower() + text[1:]
    return text


def joinStatus(*messages: str) -> str:
    said = [message.strip() for message in messages if message.strip()]
    if len(said) < 2:
        return said[0] if said else ""  # nothing to join: as it was
    parts = [message.rstrip(".").rstrip() for message in said]
    return "; ".join([parts[0], *(lowerFirst(part) for part in parts[1:])]) + "."
