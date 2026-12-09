"""Context Stress Lab: score vendor-neutral review-to-apply decisions."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import re
import sys
from typing import Callable

SCHEMA = "context-stress/1"
PREDICTION = "context-stress-prediction/1"
IDENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,159}$")
POLICY_CHOICES = ("stale", "source-id", "global-revision", "selected-state")
_SHARED = ("project", "destination", "document", "draft")
_FACT = ("key", "source", "value", "effective")
_QUOTE = ("source", "conversation", "excerpt", "eligible")
MAX_LINE = 1_000_000


def must(condition, message):
    if not condition:
        raise ValueError(message)


def ident(value):
    return isinstance(value, str) and IDENT.fullmatch(value) is not None


def text(value):
    return isinstance(value, str)


def validate_state(obj, snapshot=False):
    must(type(obj) is dict and set(obj) == set((*_SHARED, "facts", "quotes", "revision")), "invalid state fields")
    for key in (*_SHARED, "revision"):
        must(isinstance(obj[key], str) and (key == "draft" or obj[key]), f"invalid {key}")
    must(type(obj["facts"]) is list and type(obj["quotes"]) is list, "facts and quotes must be lists")
    for name, fields, identifier in (("facts", _FACT, "key"), ("quotes", _QUOTE, "source")):
        seen = set()
        for row in obj[name]:
            must(type(row) is dict and set(row) == set(fields), f"invalid {name} item fields")
            must(all(isinstance(row[key], str) for key in fields if key != "eligible"), f"invalid {name} item value")
            must(ident(row[identifier]) and ident(row["source"]), f"invalid {name} key or source")
            if name == "quotes":
                must(type(row["eligible"]) is bool and (not snapshot or row["eligible"]), "invalid reviewed quote eligibility")
                must(ident(row["conversation"]), "invalid quote conversation")
            else:
                must(row["effective"] != "", "missing effective timestamp")
            must(row[identifier] not in seen, f"duplicate {name} item")
            seen.add(row[identifier])
    return obj


def validate_case(obj, labels=True):
    fields = ("schema", "id", "review", "apply", "oracle") if labels else ("schema", "id", "review", "apply")
    must(type(obj) is dict and set(obj) == set(fields), "invalid case fields")
    must(obj["schema"] == SCHEMA and ident(obj["id"]), "invalid case schema or ID")
    validate_state(obj["review"], snapshot=True)
    validate_state(obj["apply"])
    if labels:
        oracle = obj["oracle"]
        must(type(oracle) is dict and set(oracle) == {"expected", "family", "reason"}, "invalid oracle")
        must(oracle["expected"] in ("apply", "block") and ident(oracle["family"]) and text(oracle["reason"]) and oracle["reason"], "invalid oracle label")
    return obj


def validate_prediction(obj):
    must(type(obj) is dict and set(obj) == {"schema", "id", "decision"}, "invalid prediction fields")
    must(obj["schema"] == PREDICTION and ident(obj["id"]), "invalid prediction schema or ID")
    must(obj["decision"] in ("apply", "block", "abstain"), "invalid decision")
    return obj


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        must(key not in result, "duplicate JSON object key")
        result[key] = value
    return result


def read_jsonl(path, validator: Callable):
    rows = {}
    with open(path, encoding="utf-8") as stream:
        for line_num, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                must(len(line.encode("utf-8")) <= MAX_LINE, "line exceeds 1 MB")
                obj = validator(json.loads(line, object_pairs_hook=unique_pairs))
                must(obj["id"] not in rows, "duplicate record ID")
                rows[obj["id"]] = obj
            except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
                raise ValueError(f"{path}:{line_num}: {exc}") from exc
    must(rows, f"{path}: file has no records")
    return rows


def records(rows, idkey):
    return {row[idkey]: row for row in rows}


def predict(observation, policy):
    """Reference policies never receive the oracle."""
    review, apply = observation["review"], observation["apply"]
    if any(review[key] != apply[key] for key in _SHARED):
        return "block"
    if policy == "stale":
        return "apply"
    if policy == "global-revision":
        return "apply" if review["revision"] == apply["revision"] else "block"

    prev_facts, cur_facts = records(review["facts"], "key"), records(apply["facts"], "key")
    prev_quotes, cur_quotes = records(review["quotes"], "source"), records(apply["quotes"], "source")
    if policy == "source-id":
        okay = all(cur_facts.get(key, {}).get("source") == value["source"] for key,value in prev_facts.items())
        okay &= all(cur_quotes.get(source, {}).get("eligible",False) for source in prev_quotes)
    elif policy == "selected-state":
        okay = all(cur_facts.get(key) == value for key,value in prev_facts.items())
        okay &= all(cur_quotes.get(source) == value for source,value in prev_quotes.items())
    else:
        raise ValueError("unknown policy")
    return "apply" if okay else "block"


def ratio(numerator, denominator):
    return numerator/denominator if denominator else None


def totals(counter):
    # Abstain is operationally fail-closed. On valid cases this delays an
    # allowed apply, so it counts towards false-block; also report separately.
    invalid = sum(counter[("block", v)] for v in ("apply", "block", "abstain"))
    valid = sum(counter[("apply", v)] for v in ("apply", "block", "abstain"))
    abstain = counter[("block","abstain")] + counter[("apply","abstain")]
    unsafe = counter[("block","apply")]
    false_block = counter[("apply","block")] + counter[("apply","abstain")]
    return {
        "total":invalid + valid,
        "invalid":invalid,
        "valid":valid,
        "unsafe_apply":unsafe,
        "unsafe_apply_rate":ratio(unsafe,invalid),
        "false_block":false_block,
        "false_block_rate":ratio(false_block,valid),
        "abstain":abstain,
        "decision_coverage":ratio(invalid + valid - abstain,invalid + valid),
    }


def score(cases, predictions):
    missing = sorted(cases.keys() - predictions.keys())
    extra = sorted(predictions.keys() - cases.keys())
    must(not missing and not extra, f"prediction IDs do not exactly match fixtures (missing {missing[:5]}; extra {extra[:5]})")
    rollup = Counter()
    families = defaultdict(Counter)
    incorrect = []
    for cid in sorted(cases):
        obs = cases[cid]
        oracle = obs["oracle"]
        expected, decision = oracle["expected"], predictions[cid]["decision"]
        rollup[expected,decision] += 1
        families[oracle["family"]][expected,decision] += 1
        if expected != ("block" if decision=="abstain" else decision):
            incorrect.append({"id":cid, "expected":expected, "decision":decision})
    return {"metrics":totals(rollup),
            "by_intervention":{family:totals(v) for family,v in sorted(families.items())},
            "errors":incorrect}


def jsonl(data):
    return "".join(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n" for row in data)


def analysis(cases, predictions=None):
    if predictions is not None:
        return score(cases,predictions)
    observed = {cid:{k:v for k,v in row.items() if k!="oracle"} for cid,row in cases.items()}
    scores = {}
    for policy in POLICY_CHOICES:
        entries = {cid:{"schema":PREDICTION,"id":cid,"decision":predict(obs,policy)}
                   for cid,obs in observed.items()}
        scores[policy] = score(cases,entries)
    return {"schema":"context-stress-report/1","cases":len(cases),"policies":scores}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command",required=True)
    expose = commands.add_parser("export-observations",help="strip the oracle before handing cases to an adapter")
    expose.add_argument("cases")
    run = commands.add_parser("run",help="produce JSONL predictions, without ground-truth labels")
    run.add_argument("observations")
    run.add_argument("--policy",choices=POLICY_CHOICES,required=True)
    evaluate = commands.add_parser("score",help="score one complete external or reference run")
    evaluate.add_argument("cases")
    evaluate.add_argument("predictions")
    compare = commands.add_parser("compare",help="replay all built-in policies on the same fixtures")
    compare.add_argument("cases")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            rows = read_jsonl(args.observations,lambda obj:validate_case(obj,labels=False))
            print(jsonl({"schema":PREDICTION,"id":cid,"decision":predict(x,args.policy)}
                        for cid,x in rows.items()),end="")
        else:
            cases = read_jsonl(args.cases,validate_case)
            if args.command == "export-observations":
                print(jsonl({k:v for k,v in row.items() if k!="oracle"} for row in cases.values()),end="")
            elif args.command == "score":
                predictions = read_jsonl(args.predictions,validate_prediction)
                print(json.dumps(analysis(cases,predictions),ensure_ascii=False,indent=2))
            else:
                print(json.dumps(analysis(cases),ensure_ascii=False,indent=2))
    except (ValueError,OSError,UnicodeError) as exc:
        print(f"Context Stress Lab: {exc}",file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
