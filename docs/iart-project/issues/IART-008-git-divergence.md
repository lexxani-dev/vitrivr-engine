# IART-008 — Local and remote histories diverge

| Field | Record |
|---|---|
| Discovery date | November 13, 2026; remote tip reverified November 16, 2026 |
| Component | `team/image` integration/publishing history |
| Status | Open; automatic reconciliation and push prohibited |
| Associated commits | Local baseline `860475e8`; remote `7c34d60e` |

## Observation and expected behavior

The three latest public-comparison commits are not the complete unpushed history.
At the production-correction task's start, local HEAD is
`860475e84ee1f007f6a545a1454b163a3df01fc7`; verified remote tip is
`7c34d60e1553d1ec76b0a54ba7527f65b9691412`. There are 18 local-only and 5
remote-only commits. A normal push cannot be assumed fast-forward.

Expected project handling preserves every existing commit and the completed
original-iART work. Remote obsolete candidate/caption changes overlap accepted
local cleanup; silently restoring those changes would not be a safe integration.

## Reproduction and evidence

Read `git status --short`, `git log`, `git rev-list --left-right --count
origin/team/image...HEAD` and a read-only `git ls-remote origin
refs/heads/team/image`. The existing investigation saved final refs/status and
its25 new uncommitted file list. See the
[milestone audit](../../iart-milestone-handoff.md) for the historical local/remote
commit inventories and overlap.

## Hypotheses, approach and alternatives

A previously stale remote-tracking ref initially obscured divergence. A prior
authorized fetch established it without modifying the working branch, and the
later read-only remote check confirmed that tip. This issue does not require a
new merge experiment during the ICC task.

Selected policy is preservation and explicit review. Do not reset, force-push,
merge, rebase or amend completed tagging history. Keep the ICC correction,
tests, documentation and existing uncommitted investigation logically separable.
Publishing also requires the independent licensing and user-approval conditions.

## Current changes, validation and closure

At task start the only tracked working edit is the user's FetchExportData change;
it must remain untouched. New investigation files and unrelated untracked user
documents/data must not be swept into a commit accidentally. Exact final status
and any new local commit IDs must be appended after the current task.

Closure requires a separately authorized, reviewable history-reconciliation plan
and subsequent push approval, not merely passing software tests. No such action
is selected here.
