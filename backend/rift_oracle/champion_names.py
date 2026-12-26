# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Compare catalog IDs, stage identifiers and display names without fuzzy matching."""
import unicodedata


def champion_key(value: str) -> str:
    folded = "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if c.isalnum())
    return {"wukong": "monkeyking", "renataglasc": "renata", "nunuandwillump": "nunu",
            "nunuwillump": "nunu", "jarvan4": "jarvaniv"}.get(folded, folded)
