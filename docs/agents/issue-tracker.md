# Issue tracker: Local Markdown

Issues and specs live as Markdown files in `.scratch/`.

## Conventions

- One feature per directory: `.scratch/<feature-slug>/`.
- Spec: `.scratch/<feature-slug>/spec.md`.
- Implementation tickets: `.scratch/<feature-slug>/issues/<NN>-<slug>.md`.
  Number from `01`, with one file per ticket.
- Record triage state in a `Status:` line near the top.
  Use the role strings in `triage-labels.md`.
- Append comments and conversation history under `## Comments`.

## Publishing and fetching

When a skill says "publish to the issue tracker", create the spec or
ticket file at the corresponding path above, creating directories as needed.

When a skill says "fetch the relevant ticket", read the referenced file.
The user normally supplies its path or number.

## Wayfinding operations

Used by `/wayfinder`:

- Map: `.scratch/<effort>/map.md`, containing Notes, Decisions-so-far,
  and Fog.
- Child ticket: `.scratch/<effort>/issues/NN-<slug>.md`, numbered from `01`.
  Put the question in the body.
- Type: record `research`, `prototype`, `grilling`, or `task` in `Type:`.
- Blocking: record dependencies in `Blocked by: NN, NN`.
  A ticket is unblocked when all listed tickets are `resolved`.
- Frontier: select the first ticket by number that is open, unblocked,
  and unclaimed.
- Claim: set `Status: claimed` and save before starting work.
- Resolve: append the answer under `## Answer`, set `Status: resolved`,
  then append a gist and file link to Decisions-so-far in the map.

Wayfinding uses `claimed` and `resolved` as workflow statuses;
ordinary triage uses the roles in `triage-labels.md`.
