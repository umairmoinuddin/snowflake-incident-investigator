"""Optional loopback-only prompt baseline and independent model grading on synthetic cases."""

import json
from http.client import HTTPConnection

from investigator import ACTIONS, Investigation, classify, snapshot

MODEL = "llama3.2:latest"
RULES = """Route a data incident. If either timestamp is missing or source age exceeds report age, choose REVIEW. If extra rows > 0 choose REVIEW for report age > 15 and DUPLICATES otherwise. Without duplicates choose SOURCE for source age > 15, else REPORT for report age > 15, else HEALTHY. Ages in minutes."""


def request(path, payload=None):
    conn = HTTPConnection("127.0.0.1", 11434, timeout=90)
    try:
        conn.request(
            "POST" if payload else "GET",
            path,
            json.dumps(payload) if payload else None,
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(response.status)
        return json.loads(response.read())
    finally:
        conn.close()


def infer(prompt, labels):
    schema = {
        "type": "object",
        "properties": {"choice": {"type": "string", "enum": labels}},
        "required": ["choice"],
        "additionalProperties": False,
    }
    raw = request(
        "/api/generate",
        {
            "model": MODEL,
            "prompt": prompt,
            "format": schema,
            "stream": False,
            "options": {"temperature": 0, "seed": 11, "num_predict": 48},
        },
    )
    result = json.loads(raw["response"])
    if set(result) != {"choice"} or result["choice"] not in labels:
        raise ValueError("Invalid model decision")
    return result["choice"]


def run():
    digest = next(
        m["digest"] for m in request("/api/tags")["models"] if m["name"] == MODEL
    )
    rows = []
    for case, metrics in sorted(snapshot().items()):
        env = Investigation(metrics)
        for _ in range(2):
            choice = infer(
                RULES
                + " Choose one tool to read. Read freshness and quality once each. Evidence so far: "
                + json.dumps(env.evidence),
                ["quality", "freshness"],
            )
            env.read(choice)
        proposal = infer(
            RULES + " Choose a route using this evidence: " + json.dumps(env.evidence),
            list(ACTIONS),
        )
        verified = env.conclude(proposal)["verified"]
        # Independent context; the same model family is a potential source of correlated errors.
        judge = infer(
            RULES
            + " Grade this proposal. Fail unless both freshness and quality are present and the route is correct. "
            + json.dumps({"route": proposal, "evidence": env.evidence}),
            ["pass", "fail"],
        )
        rows.append(
            {
                "case": case,
                "calls": [c["tool"] for c in env.calls],
                "proposal": proposal,
                "expected": classify(metrics),
                "verified": verified,
                "judge": judge,
                "agreement": (judge == "pass") == verified,
            }
        )
    return {"model": MODEL, "digest": digest, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
