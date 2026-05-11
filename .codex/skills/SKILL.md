---
name: skill-writing
description: Use when creating or editing an agent skill in this repository. Follow this to keep skills concise, self-contained, and easy for a first-time agent to execute.
---

# Skill Writing

## Goal

Write skills that a first-time agent can execute without chat history.

## Required Structure

Every `SKILL.md` must have:

```yaml
---
name: short-skill-name
description: Use when ...
---
```

Then write the body in this order:

1. **When to use**: one short paragraph.
2. **Source of truth**: files or directories the agent must trust.
3. **Workflow**: ordered steps the agent must follow.
4. **Commands**: copyable commands.
5. **Safety rules**: forbidden inputs, tools, or data access.
6. **Finish checklist**: checks before reporting completion.

## Writing Rules

- Write instructions, not background.
- Do not describe history, prior runs, or design evolution.
- Use stable terms; avoid new vocabulary unless necessary.
- Prefer short imperative sentences.
- Keep examples executable.
- Keep the main `SKILL.md` concise; move long details to `reference/` only when needed.
- Do not create extra docs such as `README.md`, `CHANGELOG.md`, or quick-reference files.

## Santa Skill Rules

For `santa_skills/santa/SKILL.md`:

- It is the only main skill for Santa tasks.
- The structured run directory is the durable state.
- Do not create `wiki/`, `scientific_context/`, or markdown run logs by default.
- Every nontrivial action must use `propose -> select -> start -> execute -> complete/fail`.
- Training must not read hidden labels, test labels, private labels, or feedback not recorded in `workspace/evidence.csv`.
- Hidden-label scoring, benchmark scoring, or experimental feedback must use `EVALUATE_MODEL` or `GET_FEEDBACK` and write to `feedback/`.
- Failed workers and failed commands must be recorded with `fail`.
