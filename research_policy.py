"""Local policy-gradient experiment on the read-only incident simulator."""

import json
from itertools import product

import torch
from investigator import ACTIONS, Investigation, classify, snapshot
from torch import nn

torch.set_num_threads(1)
TOOLS = ["freshness", "quality"]
ROUTES = list(ACTIONS)


def audit(metrics, calls, proposal):
    investigation = Investigation(metrics)
    for name in calls:
        if name not in TOOLS:
            return False
        investigation.read(name)
    return investigation.conclude(proposal)["verified"]


def train(seed, balanced=False, holdout=None):
    torch.manual_seed(seed)
    fixtures = snapshot()
    test = [fixtures[k] for k in sorted(fixtures)]
    challenge = [
        m
        for m in product(
            (None, 1, 7, 14, 17, 23, 59, 90), (2, 9, 14, 17, 29, 60, 100), (0, 3)
        )
        if m not in test
    ]
    trainset = [
        x
        for x in product(
            (None, 0, 3, 10, 15, 16, 25, 50), (5, 10, 15, 16, 30, 55), (0, 1)
        )
        if x not in test
    ]

    if holdout:
        trainset = [r for r in trainset if not holdout(r)]
        challenge = [r for r in challenge if holdout(r)]

    # Tabulate the real simulator's observations and grader before sampling.
    def environment(rows):
        table = []
        rewards = []
        for m in rows:
            env = Investigation(m)
            f = env.read("freshness")
            q = env.read("quality")
            s, r = f["source_minutes"], f["report_minutes"]
            missing = s is None or r is None
            s, r = s or 0, r or 0
            table.append(
                [
                    s / 60,
                    r / 60,
                    float(s > 15),
                    float(r > 15),
                    float(s > r),
                    float(missing),
                    float(q["extra_rows"] > 0),
                ]
            )
            rewards.append([float(env.conclude(p)["verified"]) for p in ROUTES])
        return torch.tensor(table), torch.tensor(rewards)

    model = nn.Sequential(
        nn.Linear(9, 32),
        nn.Tanh(),
        nn.Linear(32, 32),
        nn.Tanh(),
        nn.Linear(32, 2 + len(ROUTES)),
    )
    opt = torch.optim.Adam(model.parameters(), lr=0.009)

    def rollout(env, sample):
        obs, rewards = env
        n = len(obs)
        mask = torch.zeros(n, 2)
        logp = torch.zeros(n)
        entropy = torch.zeros(n)
        actions = []
        for t in range(3):
            state = torch.cat(
                (mask, obs[:, :6] * mask[:, :1], obs[:, 6:] * mask[:, 1:]), 1
            )
            logits = model(state)
            dist = torch.distributions.Categorical(
                logits=logits[:, :2] if t < 2 else logits[:, 2:]
            )
            action = dist.sample() if sample else dist.probs.argmax(1)
            logp = logp + dist.log_prob(action)
            entropy = entropy + dist.entropy()
            actions.append(action)
            if t < 2:
                mask = mask.scatter(1, action[:, None], 1.0)
        outcome = rewards[torch.arange(n), action]
        complete = mask.sum(1) == 2
        reward = outcome * complete + 0.25 * complete
        return actions, logp, reward, entropy

    def assess(cases):
        with torch.no_grad():
            actions, *_ = rollout(environment(cases), False)
        rows = []
        for i, m in enumerate(cases):
            calls = [TOOLS[int(t[i])] for t in actions[:2]]
            proposal = ROUTES[int(actions[-1][i])]
            rows.append(
                {
                    "case": i,
                    "tools": calls,
                    "proposal": proposal,
                    "expected": classify(m),
                    "answer_ok": proposal == classify(m),
                    "trace_ok": audit(m, calls, proposal),
                }
            )
        return rows

    before = assess(test)
    env = environment(trainset)
    # Reweight rare routes without changing the verification rule.
    weights = 1 / (env[1].sum(0).clamp_min(1))
    weights = env[1] @ weights
    weights = weights / weights.mean() if balanced else torch.ones_like(weights)
    for _ in range(420):
        _, lp, reward, entropy = rollout(env, True)
        loss = -(weights * ((reward - reward.mean()) * lp + 0.04 * entropy)).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    after = assess(test)
    stress = assess(challenge)
    if holdout:

        def key(m):
            s, r, e = m
            return ((s or 0) > 15, r > 15, (s or 0) > r, s is None, e > 0)

        lookup = {key(m): classify(m) for m in trainset}
        if any(key(m) in lookup for m in challenge):
            raise ValueError("Pattern leakage")
        return dict(
            seed=seed,
            train=len(trainset),
            n=len(stress),
            lookup_coverage=0,
            rule_verified=sum(audit(m, TOOLS, classify(m)) for m in challenge),
            verified=sum(r["trace_ok"] for r in stress),
            rows=stress,
        )
    return {
        "seed": seed,
        "balanced": balanced,
        "challenge": {
            route: {
                "n": sum(r["expected"] == route for r in stress),
                "correct": sum(
                    r["expected"] == route and r["trace_ok"] for r in stress
                ),
            }
            for route in ROUTES
        },
        "train": len(trainset),
        "before": before,
        "after": after,
        "oracle_verified": sum(audit(m, TOOLS, classify(m)) for m in test),
        "omitted_tool_false_passes": sum(
            not audit(m, ["freshness"], classify(m)) for m in test
        ),
    }


if __name__ == "__main__":
    print(json.dumps([train(seed, b) for b in (False, True) for seed in (11, 29, 47)]))
