"""Generate the fictional, deterministic Context Stress Lab corpus."""
from copy import deepcopy
import argparse
import hashlib
import random

from lab import SCHEMA, jsonl, validate_case

SEED = 34021
VARIANTS = 8
FAMILIES = (
    ("unchanged", "apply", "No relevant state changed."),
    ("unselected_fact", "apply", "An unrelated key was added to the same project."),
    ("other_workspace_revision", "apply", "Another project's edit changed the shared revision only."),
    ("historical_revision", "apply", "Past evidence was edited; the reviewed winners are unchanged."),
    ("new_unselected_quote", "apply", "An additional candidate is eligible but was not selected."),
    ("candidate_rank_eviction", "apply", "An unchanged selected citation fell out of top-K but is still directly eligible. Ranking is not represented in the portable state."),
    ("row_reorder", "apply", "Serialization order changed but the selected facts and excerpts are identical."),
    ("empty_unchanged_approval", "apply", "The user reviewed an empty context with stable route and draft."),
    ("fact_source_replaced", "block", "The winning fact's provenance changed."),
    ("fact_same_source_value", "block", "The reviewed value no longer matches, even though source ID is unchanged."),
    ("fact_same_source_effective", "block", "The reviewed effective timestamp no longer matches, under the same source ID."),
    ("fact_absent_or_conflicted", "block", "There is no longer an unambiguous current winner for one selected key."),
    ("timed_activation", "block", "A scheduled value took effect without a database write."),
    ("quote_edited_in_place", "block", "The selected source still qualifies, but its excerpt changed."),
    ("quote_revoked", "block", "The selected source is no longer eligible in the active project."),
    ("quote_deleted", "block", "The selected quote is unavailable."),
    ("quote_conversation_changed", "block", "The same quote ID points to different conversation provenance."),
    ("draft_edit", "block", "The draft content changed after review."),
    ("draft_whitespace", "block", "The draft has different exact content after review."),
    ("destination_edit", "block", "The destination changed."),
    ("browser_document_replaced", "block", "The editor document identity changed."),
    ("project_switch", "block", "Apply targets a different logical project."),
)

DOMAINS = (
    ("greenhouse-prototype","sensor board","next week"),
    ("school-play","costume plan","Friday"),
    ("community-kitchen","fridge inspection","the weekend"),
    ("music-festival","stage rehearsal","Tuesday"),
    ("museum-archive","photo archive","next month"),
    ("science-fair","weather vane","Monday"),
    ("bird-survey","survey location","Thursday"),
    ("public-library","room booking","Wednesday"),
)


def scenario(rng, family, label, reason, variant):
    project, subject, when = DOMAINS[variant]
    marker = rng.randrange(100,1000)
    fact = {"key":"status","value":f"The {subject} is paused until {when}.",
            "effective":"2031-05-12T17:00:00Z","source":f"obs-{marker}"}
    owner = {"key":"owner","value":"Working group","effective":"2031-04-01T00:00:00Z","source":"obs-team"}
    quote = {"source":f"quote-{marker}","conversation":f"thread-{marker}",
             "excerpt":f"I drafted a {subject} checklist. A final approval is still pending.","eligible":True}
    review = {"project":project,"document":f"doc-{marker}","destination":f"local://example/{project}",
              "draft":f"What should we do about the {subject}?","revision":f"r{marker}-before",
              "facts":[fact,owner],"quotes":[quote]}
    if family == "empty_unchanged_approval":
        review["facts"] = []
        review["quotes"] = []
    update = deepcopy(review)
    commits = {
        "unselected_fact","other_workspace_revision","historical_revision","new_unselected_quote",
        "candidate_rank_eviction","fact_source_replaced","fact_same_source_value","fact_same_source_effective",
        "fact_absent_or_conflicted","quote_edited_in_place","quote_revoked","quote_deleted",
        "quote_conversation_changed",
    }
    if family in commits:
        update["revision"] = f"r{marker}-after"
    if family == "unselected_fact":
        update["facts"].append({**fact,"key":"weather","value":"Forecast was clear."})
    elif family in ("new_unselected_quote","candidate_rank_eviction"):
        for index in range(1 if family=="new_unselected_quote" else 5):
            update["quotes"].append({**quote,"source":f"related-{index}","excerpt":f"I compared checklist version {index}."})
    elif family == "row_reorder":
        update["facts"].reverse()
    elif family == "fact_source_replaced":
        update["facts"][0].update(source="obs-replacement")
    elif family in ("fact_same_source_value","timed_activation"):
        update["facts"][0].update(value=f"The {subject} is approved for a private trial.")
    elif family == "fact_same_source_effective":
        update["facts"][0].update(effective="2031-05-13T17:00:00Z")
    elif family == "fact_absent_or_conflicted":
        update["facts"].pop(0)
    elif family == "quote_edited_in_place":
        update["quotes"][0].update(excerpt="The checklist is no longer current.")
    elif family == "quote_revoked":
        update["quotes"][0].update(eligible=False)
    elif family == "quote_deleted":
        update["quotes"].clear()
    elif family == "quote_conversation_changed":
        update["quotes"][0].update(conversation="thread-redirection")
    elif family == "draft_edit":
        update["draft"] += " Do not mention the budget."
    elif family == "draft_whitespace":
        update["draft"] += "\n"
    elif family == "destination_edit":
        update["destination"] += "/different"
    elif family == "browser_document_replaced":
        update["document"] += "-new"
    elif family == "project_switch":
        update["project"] = "separate-project"
    entropy = rng.getrandbits(128)
    opaque = hashlib.blake2s(f"{entropy}".encode(),digest_size=12).hexdigest()
    return validate_case({"schema":SCHEMA,"id":f"case-{opaque}","review":review,"apply":update,
                          "oracle":{"expected":label,"family":family,"reason":reason}})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",default="fixtures/continuity.jsonl")
    args=p.parse_args()
    rng=random.Random(SEED)
    cases=[scenario(rng,*family,variant) for family in FAMILIES for variant in range(VARIANTS)]
    rng.shuffle(cases)
    with open(args.output,"w",encoding="utf-8") as file:
        file.write(jsonl(cases))

if __name__=="__main__":
    main()
