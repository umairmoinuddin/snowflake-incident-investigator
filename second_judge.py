"""A second family on the same 100 fixed examples. Binary next-token choice."""

import json
import sys
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from panel import RULES, cases, truth, compare


@torch.no_grad()
def evaluate(path):
    torch.set_num_threads(4)
    model = AutoModelForCausalLM.from_pretrained(
        path, local_files_only=True, attn_implementation="eager"
    ).eval()
    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
    tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    ids = [tok.encode(" " + s, add_special_tokens=False) for s in ["Yes", "No"]]
    assert all(len(t) == 1 for t in ids)
    items = list(cases().items())
    labels = {}
    for i in range(0, len(items), 8):
        batch = items[i : i + 8]
        prompts = [
            RULES + " " + json.dumps(row) + " Is the proposed route correct? Answer:"
            for _, row in batch
        ]
        raw = tok(prompts, return_tensors="pt", padding=True)
        logits = model(**raw, use_cache=False, logits_to_keep=1).logits[:, 0]
        for (key, _), scores in zip(batch, logits, strict=True):
            labels[key] = "pass" if scores[ids[0][0]] > scores[ids[1][0]] else "fail"
    result = compare({k: truth(row) for k, row in items}, labels)
    return dict(
        model="HuggingFaceTB/SmolLM2-135M", labels=labels, rule_comparison=result
    )


if __name__ == "__main__":
    print(json.dumps(evaluate(sys.argv[1]), indent=2))
