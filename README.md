# GhostFacts

**Your AI still believes a fact you already corrected.**

Formerly Context Stress Lab, GhostFacts tests what happens when evidence changes between review and Apply.

GhostFacts is a vendor-neutral replay harness for review-to-Apply policies. A preview can be accurate and still become unsafe to apply a moment later: the source was revoked, a same-ID fact was corrected, a scheduled decision took effect, or the draft changed. Conversely, a file changed in another project and the reviewed pack is still good. The harness measures both failures.

It runs locally, with Python 3.10+ and **no dependencies or model account**. It does not read live chats, call a model, or apply anything to an actual editor.

## 60-second demo

Suppose a user approved “the workshop is paused,” then the value changed to “private trial approved,” but its source ID stayed the same. A source-ID pin still applies the old review. A selected-state check refuses it. Run the four reference policies locally to see both unsafe applies and unnecessary interruptions:

```sh
python3 lab.py compare fixtures/continuity.jsonl > report.json
python3 -c 'import json; r=json.load(open("report.json")); print({k: (v["metrics"]["unsafe_apply"], v["metrics"]["false_block"]) for k,v in r["policies"].items()})'
```

The output pairs are `(unsafe applies, false blocks)`: stale `(72, 0)`, source-ID `(40, 0)`, global revision `(8, 40)`, and selected-state `(0, 0)`.

## Use your own policy

```sh
python3 lab.py compare fixtures/continuity.jsonl > report.json
python3 -m unittest discover -s tests -v
```

Use the same fixtures to compare a policy from any language without passing labels to that adapter:

```sh
python3 lab.py export-observations fixtures/continuity.jsonl > observations.jsonl
python3 lab.py run observations.jsonl --policy source-id > predictions.jsonl
python3 lab.py score fixtures/continuity.jsonl predictions.jsonl
```

Replace the middle command with your adapter. For example, evaluate a memory service’s read/approve/apply harness against the observed pre/post state and emit one decision record per ID. The report lists the exact IDs of mistakes and breaks rates down by intervention family. See [protocol.md](protocol.md) for the transport contract.

## Reference run

176 paired episodes, 22 intervention families across eight fictional work domains. Every policy receives the same cases. No model calls.

| Policy | Unsafe applies / 112 invalid | False blocks / 64 valid |
| --- | ---: | ---: |
| Reuse reviewed snapshot | 72 | 0 |
| Recheck source IDs | 40 | 0 |
| Pin whole-workspace revision | 8 | 40 |
| Recheck selected state | 0 | 0 |

All four reference policies first require the exact same project, destination, document and draft. The differences concern memory validation: source IDs miss new facts under an unchanged ID; whole-workspace pinning detects data writes but falsely blocks unrelated work and misses clock-only state transitions. Direct comparison of intentionally selected facts and excerpts is designed to match this corpus’s policy oracle. Its zero errors here do not validate a live integration or establish broader accuracy.

Rebuild byte-for-byte:

```sh
python3 generate.py --output fixtures/continuity.jsonl
python3 lab.py compare fixtures/continuity.jsonl > research/reference_report.json
```

## What this does not measure

These are policy decisions on two recorded state snapshots. The eight variants of each intervention are not independent user interactions. The corpus is intentionally enriched for failures and cannot estimate real incident rates. It does not test whether an LLM writes a better answer, whether another system computes eligibility correctly, or whether a race can occur between validation and the final editor write. Use independently authored holdouts and live-system traces to test those claims. No credential, assistant export, local database, or model account is required.

## Contribute a case

Found a review-to-Apply failure the demo misses? [Share a fictional example in issue #1](https://github.com/YashwanthNarayan/GhostFacts/issues/1). No pull request required.

## License

[MIT](LICENSE). The included fixtures are fictional.
