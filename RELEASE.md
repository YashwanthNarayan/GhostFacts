# Release handoff

The starter repository is standalone and intentionally uses no model, vendor SDK, network service, or private archive. Contents are code, schemas, tests, and a synthetic corpus. This source tree is distributed under the MIT License; its fixture data is synthetic.

Before publishing:
- Run the clean checkout tests and regenerate the fixtures/report.
- Use the CLI to score one imported prediction file from a genuinely separate integration.
- Keep private corpora and outputs outside version control. The public fixture is diagnostic; keep any confirmatory holdout independently authored and unpublished.
- Describe claims in raw conditional counts (with denominators), not as estimates about production incidents, adoption, or model answer accuracy.
