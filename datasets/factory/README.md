# Dataset Factory

`datasets/factory/scenarios/*.json` contains reviewed source inputs for the
AI-assisted parametric CAD sample factory. A scenario describes the controlled
geometry, versions, revision records, injected changes, and expected review
outcomes before any DXF is generated.

AI tools may propose candidate scenarios, layout ideas, naming variants, or
defect combinations, but AI output is not a trusted outcome source. Every
trusted `expectedOutcomes` entry must be derived from controlled defects by the
validation code, such as `derived_rule_codes`, and reviewed before entering the
repository.

The factory will generate DXF files deterministically from accepted scenarios.
Generated samples are AGPL-compatible project artifacts used to prove regression
behavior for parsing, preview, rule review, and version comparison. They do not
prove compliance with any ship classification society rule or replace real
authorized ship CAD drawings.

Intermediate AI responses, rejected candidates, exploratory prompts, temporary
downloads, and private experiments must stay outside Git under
`.run/dataset-factory/`.
