"""Remove entire fault families before training. Rule verification is an oracle."""

import json

from research_policy import train

FAMILIES = {
    "missing source": lambda m: m[0] is None,
    "late report with duplicates": lambda m: m[1] > 15 and m[2] > 0,
    "upstream delay": lambda m: m[0] is not None and 15 < m[0] <= m[1] and not m[2],
}
if __name__ == "__main__":
    print(
        json.dumps(
            {
                name: [train(seed, True, condition) for seed in (11, 29, 47)]
                for name, condition in FAMILIES.items()
            },
            indent=2,
        )
    )
