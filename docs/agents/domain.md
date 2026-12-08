# Domain docs

## Before exploring

Read the root `GLOSSARY.md` and relevant ADRs under `docs/adr/`.

If these files are absent, proceed silently.
The domain-modeling skill creates them when terms or decisions
are resolved.

## Layout

This repo uses a single bounded context:

- `GLOSSARY.md`: domain vocabulary.
- `docs/adr/`: architecture decision records.

## Vocabulary

Use glossary terms when naming domain concepts in issues, proposals,
hypotheses, and tests.

If a needed concept is missing, reconsider whether it belongs to the
domain or note the gap for domain-modeling.

## Decision conflicts

If a proposal contradicts an ADR, identify the ADR and explain why
the decision should be reopened.
