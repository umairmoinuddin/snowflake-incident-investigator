# Can a local model grade routing proposals?

A balanced synthetic panel contains 20 examples for each of five expected routes. Half of the proposals in each group are correct. On this panel Llama 3.2 passed all 50 wrong proposals and rejected 7 of 50 correct ones. Agreement with the rule was **43/100**, below the 50/100 constant-pass baseline. The judge has no authority to approve a route.

[Case generator and scorer](panel.py) · [Model digest and output](panel-judge.json) · [Blank packet](panel-blank.json)

Use Python 3.12. With the recorded model served by local Ollama, run `python panel.py judge > observed.json`. This experiment gives the model all three fields. It differs from the original six agent trajectories, which can omit a tool.

## Two-person review protocol

1. Give each independent reviewer only a copy of panel-blank.json. Keep the model predictions and rule implementation hidden. Ask reviewers to work separately and preserve the rubric and case fields.
2. Each reviewer fills each ID under labels with pass for a correct route, fail for an incorrect route or unsure when unable to decide. Save results outside the repository.
3. Run `python panel.py /path/to/first.json /path/to/second.json`. The script checks the two files, IDs, rubric and examples. It cannot establish reviewer independence.
4. Report raw three-way agreement and Cohen’s kappa for each pair. False passes and rejections use the first member of each pair as reference and exclude unsure calls. Review every unresolved ID before claiming consensus. Preserve original ratings separately.

No human ratings have been collected. The model and rule comparison cannot establish agreement with people.
