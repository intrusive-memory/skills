---
type: skill
name: draft-pr-ci-gate
description: Make a repo's GitHub Actions test suite skip draft pull requests and run only once a PR is marked ready for review, then require those checks to be green before merging into the integration branch (usually `development`). Use whenever the user says "don't run CI on drafts", "only test ready PRs", "gate CI on ready for review", "require clean tests to merge into development", "set up the draft PR CI pattern", or asks to apply this pattern to another repo. Edits the workflow (`ready_for_review` trigger + per-job `if: !draft`), applies branch protection with `gh api`, and documents the rule in the repo's AGENTS.md / CLAUDE.md. Idempotent — safe to re-run on a repo that already has part of the pattern.
allowed-tools: Bash, Read, Edit, Write, AskUserQuestion
---

# Draft PR CI Gate

Establishes one convention across repos: **a draft PR is a workspace, a ready PR is a merge request.** CI minutes (often expensive Apple Silicon runners) are only spent on PRs that are up for merge, and the integration branch cannot take a PR whose tests have not passed.

## The pattern

1. **Workflow trigger** — add `ready_for_review` to the `pull_request` event types. It is *not* in GitHub's default set (`opened`, `synchronize`, `reopened`), so without it, promoting a draft never starts the suite.
2. **Job gate** — every job gets `if: ${{ !github.event.pull_request.draft }}`. Drafts still receive `opened`/`synchronize` events, but all jobs skip. (A workflow-level `if` does not exist; gate each job. A matrix job takes the `if` at the job level too.)
3. **Branch protection** — the integration branch requires the test jobs' *check names* (the job `name:` values, not the job ids) to pass. Skipped jobs report `skipped`, which GitHub treats as neutral, and a draft is not mergeable anyway — once the PR is ready the suite runs and the real result gates the merge.
4. **Docs** — record the rule in the repo's agent instructions so future sessions open drafts and promote them deliberately.

## Procedure

Do the work on a one-off fix branch (`fix/ci-draft-gate`) cut from the integration branch, and open it as a **ready** PR — it is the change that enables the pattern, so it should be tested.

### 1. Find the test workflows

```bash
ls .github/workflows
grep -ln "pull_request" .github/workflows/*.yml
```

Only gate workflows whose jobs are *tests or builds that gate merging*. Leave release, publish, CDN, and scheduled workflows alone.

### 2. Edit each gated workflow

Trigger block — keep the existing `branches:` filter and add `types:`:

```yaml
on:
  pull_request:
    branches: [main, development]
    types: [opened, synchronize, reopened, ready_for_review]
```

Every job:

```yaml
jobs:
  test-macos:
    name: Test macOS
    if: ${{ !github.event.pull_request.draft }}
    runs-on: macos-26
```

Add a short comment at the trigger explaining why `ready_for_review` is there; the next person will otherwise "simplify" it away.

Verify with `grep -n "if: \${{ !github.event.pull_request.draft }}" <file>` that the count equals the number of jobs.

### 3. Apply branch protection to the integration branch

Collect the check names (`name:` of each gated job you want required). Check what `main` already requires so the two branches stay consistent:

```bash
gh api repos/OWNER/REPO/branches/main/protection --jq '.required_status_checks'
gh api repos/OWNER/REPO/branches/development/protection 2>&1 | head -3   # 404 = not protected yet
```

Write the payload and apply it:

```json
{
  "required_status_checks": { "strict": false, "contexts": ["Test macOS", "UI Tests"] },
  "enforce_admins": false,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": true,
    "require_code_owner_reviews": false,
    "required_approving_review_count": 0
  },
  "restrictions": null,
  "required_linear_history": false,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": false
}
```

```bash
gh api --method PUT repos/OWNER/REPO/branches/development/protection --input protection.json \
  --jq '{contexts: .required_status_checks.contexts, strict: .required_status_checks.strict}'
```

Choices baked in, and why:

- `strict: false` — the PR head must be green, but need not be rebased onto the latest integration branch. With many small PRs landing on `development`, `strict: true` invalidates every open PR's checks on each merge. Use `strict: true` only for the `development → main` gate.
- `enforce_admins: false` — keeps the repo's "direct pushes to development are allowed for chores" convention working for the owner. If the repo forbids direct pushes, set it `true`.
- Reviews required with **0 approvals** and stale reviews dismissed — mirrors the usual `main` setting: the PR must exist (no merging a bare branch) but a solo maintainer is not blocked waiting on themselves. Raise the count if the repo has reviewers.
- Always read the repo's documented protection for the branch *before* PUTting: the PUT replaces the whole rule set, so carry forward anything the docs or the existing rule already required.

If the repo uses **rulesets** instead of classic protection (`gh api repos/OWNER/REPO/rulesets` returns entries), add a `required_status_checks` rule to the ruleset targeting the branch instead of PUTting classic protection.

### 4. Document it

In `AGENTS.md` (CI section) and `CLAUDE.md` (CI rules), add:

- "CI does not run on draft PRs; mark ready for review to run the suite."
- The required checks for the integration branch, next to the ones already listed for `main`.
- A pointer to this skill by name so the pattern is traceable.

### 5. Commit, push, PR

```bash
git add .github/workflows AGENTS.md CLAUDE.md
git commit -m "ci: skip test suite on draft PRs; require green tests to merge into development"
git push -u origin fix/ci-draft-gate
gh pr create --base development --title "ci: gate test suite on ready-for-review PRs" --body "..."
```

Open this PR **ready**, not draft — it proves the gate: the suite should run on it, and the branch-protection check should appear as required on the PR.

## Verifying

- On the PR page the required checks show as pending/running (not skipped).
- Open any other PR as a draft: the Tests workflow run shows every job `skipped`.
- Mark that draft ready: a new run starts within seconds, triggered by `ready_for_review`.
- `gh pr view <n> --json mergeStateStatus` reports `BLOCKED` until the checks pass.

## Gotchas

- **Check names must match the job `name:`** exactly, including spaces. Renaming a job silently un-requires it; update the protection contexts in the same PR (`gh api --method PUT .../protection/required_status_checks/contexts`).
- **Converting a ready PR back to draft** does not cancel a running suite; the `concurrency` group cancels on the next push.
- **`workflow_dispatch`** is unaffected; add it if someone needs to force a run on a draft.
- Repos that also trigger on `push:` to the integration branch keep that behaviour; the draft gate only touches `pull_request` jobs.
