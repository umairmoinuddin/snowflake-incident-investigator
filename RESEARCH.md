# Which incidents disappear inside a 91% score?

## Human-in-the-loop evaluation

Run `python human_review.py label` and then `python human_review.py compare`. Use the evidence and the routing rules to label each proposal as pass, fail or unsure. The first command writes one local file and refuses to overwrite it. A change in the evidence or rubric invalidates the labels. The second command flags unresolved cases. No human labels are included in this repository.

## Deterministic and model-based graders

The LLM-as-a-Judge accepted 0/1 verified successes and rejected 5/5 failures. A 5/6 agreement score conceals zero sensitivity to success. Tool-calling evaluation separately checks both read operations. The [MCP integration](agent.py) constrains available tools and the [verifier](investigator.py) checks the resulting evidence. The language model never remediates an incident.

[Project evidence and related studies](CAPABILITIES.md)

## Method

The [read-only simulator](investigator.py) exposes freshness and quality. A small neural policy chooses two reads and a route. REINFORCE rewards collecting both observations and matching the verified diagnosis. I compared uniform and inverse-frequency training with the same seeds, action budget and verifier.

| Route | Uniform | Balanced |
|---|---:|---:|
| Upstream source | 0/10 | 10/10 |
| Reporting task | 12/12 | 12/12 |
| Duplicates | 6/6 | 6/6 |
| Healthy | 6/6 | 6/6 |
| Human review | 78/78 | 78/78 |

The counts were identical across seeds. The unweighted policy achieved 80% macro recall even though it passed 91% of cases. I would monitor per-route recall before considering the aggregate score.

## Behavioral and trajectory evaluation

Omitting quality while supplying the correct answer caused six of six developer cases to fail verification. [Replay code](research_replay.py) turns the exported failed case into a deterministic regression check.

A [local Llama 3.2 baseline](research_prompt.py) passed one of six developer cases. A separate grading context using the same weights rejected all six, including the correct one. The learned policy receives engineered comparisons and the language model receives textual rules. These results compare workflows with different inputs. They do not measure the effect of fine-tuning Llama or Claude.

## Limit

The six original cases informed development. The additional 112 combinations exercise the same synthetic rules. New failure types and unseen evidence formats are the next test.

## Reproduce the study

Use the matching research versions of the six repositories listed in the [evaluation platform](https://github.com/umairmoinuddin/applied-ai-evaluation-platform/tree/research/agent-evaluation). From the platform root, install the dependencies in `acceleration/requirements.txt` with Python 3.12. Place all six checkouts under one parent directory.

```sh
python acceleration/run.py .. runs/fixed --age-days 15 --approved-simulation
```

The age and approval flags simulate a checkpoint policy. The [recorded results](research-results.json) use seeds 11, 29 and 47 on the same synthetic cases. Repeated seeds measure training variability and do not increase the number of independent cases.
