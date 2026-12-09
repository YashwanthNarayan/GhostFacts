# Portable contract and evaluation method

## JSONL documents

Machine-readable schemas: [labeled corpus](schemas/corpus.schema.json), [observations](schemas/observation.schema.json), and [predictions](schemas/prediction.schema.json). These describe individual lines; file-wide unique IDs, duplicate JSON keys, and one prediction per observation are enforced by the CLI.

One UTF-8 object per line, unique record IDs, no duplicate object keys, max 1 MB per non-empty line. Unknown fields and schema versions fail closed. Use fictional or deliberately de-identified data. Do not commit real drafts or quotes.

| Input | Record |
| --- | --- |
| Labeled corpus `context-stress/1` | `schema, id, review, apply, oracle` |
| Blind observation `context-stress/1` | Same fields without `oracle` |
| Predictions `context-stress-prediction/1` | `schema, id, decision` where decision is `apply`, `block` or `abstain` |

A state has `project`, `destination`, `document`, `draft`, `revision` (all strings), `facts` and `quotes` (lists). The state fields are snapshots supplied by the integration; no web access is implied. In the review, these lists specify precisely what was approved. At Apply the lists describe the currently visible state to the policy. The integration must include a directly revalidated, available selected quote even if it no longer appears among current recommendation results; for example, finding the approved quote by ID rather than through search.

- Fact: `{"key":"status","source":"fact-42","value":"Paused","effective":"2031-05-01T00:00:00Z"}`. The optional-to-model effective date is required as a string in this contract. Pre-normalize times; reference comparison is exact, not a date parser. An absent key is unavailable or unresolved; no fallback values are inferred.
- Quote: `{"source":"quote-7","conversation":"thread-2","excerpt":"I drafted the schedule.","eligible":true}`. The original review may include only eligible quotes; the Apply state may report missing or ineligible quotes. Treat `eligible` as an observation independently populated by the integration (authorization/trust policy plus excerpt availability), not an oracle label or assertion of truth.
- Oracle: `{"expected":"block","family":"quote_revoked","reason":"The source is no longer eligible."}`. Case authors must specify the validity and why before testing a policy. Bundled IDs are deterministically opaque; the report maps results to families. The checked-in labels are public, so create independent unpublished holdouts to prevent prior tuning.
- Prediction: `{"schema":"context-stress-prediction/1","id":"case-example","decision":"block"}`. Provide one prediction for every observation. Explicit abstention is allowed; partial or duplicated submissions fail to avoid cherry-picking.

## Denominators

- **Unsafe-apply rate**: invalid cases permitted ÷ all invalid cases. `block` and `abstain` do not modify the draft in this model.
- **False-block rate**: valid cases denied or abstained ÷ all valid cases. An abstention requires another human review even though the operation was allowed.
- **Decision coverage**: cases with `apply` or `block` ÷ all cases. Report coverage next to risk: abstaining from everything gets zero unsafe applies but blocks every valid case.
- A class absent from a slice has a `null` rate, not zero. Report raw numerators and denominators. Do not pool these metrics into one arbitrary accuracy score.

## Study design

A predeclared intervention label is held constant across all reference policies. Generation is deterministic (seed 34021) and each intervention is instantiated in eight fictional domains with synthetic identifiers and wording. Generated episodes are repeated variants, not independent behavioral observations. The corpus deliberately overrepresents failures to diagnose policy differences; risk rates are conditional on this corpus and cannot estimate deployment incidence.

All comparator policies require unchanged project, destination, browser document and exact draft. They differ only in memory checks. The global-revision comparator models a revision increment on writes only; a system whose revision includes each effective-time transition should be scored under its own policy and reported as such. The selected-state comparator requires exact field equality for only the selected records; a candidate can move down in rank without failing, as long as it is still eligible and the approved excerpt is unchanged. The scorer itself does not discover facts, compute candidate eligibility, resolve history, verify authorization or inspect DOM.

## What to run next

1. Freeze a new holdout corpus before tuning any policy. Include disjoint domains, multiple simultaneous interventions, exact and alias destinations, unsuccessful approval, downstream rendering differences, and clock or indexing latency. Randomize scenario IDs before exposing blind observations.
2. Record actual system outcomes from a synthetic app and editor. Stamp observation and commit times, assert that the relevant events reached the system, and distinguish “submitted,” “inserted locally,” and “refused.” Use this harness to score one logged decision per ID. Do not feed private user data to this corpus.
3. Separately measure answer usefulness using blind human grading and an unchanged model/context budget. [LongMemEval](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html) addresses model answer continuity; this harness evaluates an earlier integrity decision.
4. Treat review and Apply as separate events. Borrow the concept of an operation’s externally observed consistency point from [Herlihy and Wing, *Linearizability*](https://www.cs.cmu.edu/~wing/publications/HerlihyWing90.pdf), but this endpoint comparison neither proves linearizability nor covers races after validation and before the actual write.
