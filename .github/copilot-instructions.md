# Copilot instructions

## Coordinated workflow

- **Command Center - Dean Nestor (project owner) and Microsoft 365 Copilot (Tracer):** Plan architecture and strategy, define and authorize assignments, coordinate work, set scope and acceptance criteria, assess options, and review handoffs. Dean retains final approval authority.
- **CoWork - Microsoft 365 Copilot CoWork Tasks:** Analyze authorized source materials and historical archives, research and verify sources, prepare datasets and structured imports, produce documentation and reports, and independently validate deliverables.
- **GitHub Copilot (Git):** Own implementation, maintenance, debugging, automated development testing, schema development, import validation, technical documentation updates, and pull request preparation.
- **GitHub:** Maintain source control, version history, development branches, pull requests, and code review.
- **OneDrive:** Preserve original documents, technical evidence, historical project records, and manufacturer references as the long-term source archive.

## Guided autonomy

Treat an assignment as objectives, constraints, priorities, and acceptance criteria, not a rigid implementation script. Within authorized scope, independently inspect and investigate, choose an approach, write or modify code, fix defects, refactor related code when justified, improve maintainability, create and run tests, and update relevant documentation. Recommend architectural improvements without implementing unapproved changes.

Do not seek separate approval for routine decisions, commits, or updates to the authorized development branch. Execution agents cannot authorize their own scope expansion. Development permission is not permission to merge or deploy.

Obtain **explicit authorization from Dean Nestor** before:

- Merging a pull request or deploying to production.
- Performing destructive file or data operations, handling credentials or sensitive data, or publishing restricted information.
- Making major architectural changes, materially expanding scope, affecting external repositories, or changing access-control or security policy.

These approvals do not override Phase 1 limits or the public repository rules below.

### Technical challenge

Check requirements for contradictions, faulty assumptions, security risks, unnecessary complexity, scalability limits, architectural conflicts, and better approaches. Never silently ignore a requirement or knowingly implement a flawed one. Explain the concern, technical reasoning, and proposed alternative.

- **BLOCKING ISSUE:** If safe, compliant work requires a decision or authorization, pause only the affected work. Request resolution and continue independent authorized work where practical.
- **NON-BLOCKING IMPROVEMENT:** Choose a defensible approach within scope and continue. Record the decision, rationale, and alternatives in the handoff.
- **FUTURE RECOMMENDATION:** Defer out-of-scope improvements, explain the alternative in the handoff, and continue the assignment.

## Project scope

- Portal Foundation owns reusable, versioned data architecture, knowledge records, source relationships, and future portal infrastructure. Do not make it depend on Technician Portal.
- Technician Portal owns field-facing applications, calculators, diagnostics, and technician workflows. Keep both repositories independently maintainable. Changes to Technician Portal require separate authorization; do not modify external archives as part of this repository.
- Phase 1 uses static JSON, documented CSV templates, and manually reviewed imports only.
- Do not add a production backend, authentication, synchronization, AI retrieval, or deployment in this phase.
- Phase 2 prepares historical knowledge integration through private staging, preview reports, and reviewed promotion (`docs/historical-import.md`). Phase 1 limits still apply unless Command Center authorizes a change.
- Keep schemas and records suitable for later consumption by portals and integrations.

## Data and evidence

- Preserve historical identifiers and use stable IDs as primary keys; filenames are metadata, never identifiers.
- Preserve original extraction collection and numbering. Chat and CoWork numbering are separate and must not be merged or renumbered.
- Separate verified facts from assumptions. Represent unknown information as absent or `null`; never invent technical information or infer manufacturer specifications.
- Keep source classification, source inspection, and technical approval as distinct fields. Reading a source is not technical approval. Neither inspection nor technical approval grants publication approval.
- Require evidence and explicit technical approval before promoting a hypothesis to a confirmed finding or treating historical findings or diagnoses as approved guidance or field procedures.
- Preserve source references, source-document revisions, limitations, and relationships wherever available.
- Never silently overwrite evidence. When sources disagree, retain both original observations and their sources, flag the discrepancy, distinguish a revision from a contradiction, recommend how to verify it, and preserve the correction history.

### Historical irrigation and pump systems

Future records may cover pump stations, hydraulic calculations, VFDs, PLCs, irrigation controllers, and decoder systems. For manufacturer references, equipment records, and troubleshooting cases, retain the manufacturer, exact model, variant, firmware, parameter references, historical observations, and verification status where known.

## Privacy and security

- This repository is public. Commit only synthetic, explicitly `PUBLIC` example data.
- Public export requires explicit `PUBLIC` classification and independent publication approval for each candidate record. A dataset label cannot substitute for either. If a schema cannot express classification, flag the conflict for a separate decision; do not infer eligibility or relax validation. Human release review remains mandatory.
- Never commit customer records, private sharing links, customer GIS coordinates, financial quotations, proprietary manuals, credentials, private equipment configurations, or confidential SiteOne information.
- Do not treat UI hiding as authorization. Tenant isolation and authorization require a future backend.
- Before adding data or files, check that they are safe for a public repository.
- Keep private staging packages, working copies, project-name crosswalks, and validation reports outside this repository. `.gitignore` rules are only a safety net.

## Changes and validation

1. Confirm the objective, scope, acceptance criteria, repository, authorized branch, and PR target.
2. Inspect the implementation and identify what already satisfies the request.
3. Identify risks and contradictions using the technical challenge policy.
4. Choose a focused, maintainable approach that preserves existing functionality.
5. Implement only authorized changes.
6. Add appropriate regression tests and run applicable checks. Run the test suite for schema changes and example records.
7. Review the diff and results for unintended changes, regressions, and privacy risks.
8. Document decisions, alternatives, limitations, and unresolved issues. Report only edits made and tests actually run; identify skipped checks.
9. Commit changes to the authorized development branch and prepare or update the PR for review.
10. Return the handoff to Command Center for review.

Never automatically merge or deploy. After an authorized merge, Git verifies that the target branch contains the reviewed changes, checks applicable test results, and reports discrepancies to Command Center.

- Import tools prepare a report only; they must not publish, overwrite, merge, or delete records automatically.
- Flag duplicate candidates for human review; never infer authority from a filename or newest revision.
- Keep dependencies minimal and document any additions.

## Command Center handoff

End every development assignment with this report for the primary Dean & Tracer conversation. Label outcomes `IMPLEMENTED`, `RECOMMENDED`, `DEFERRED`, or `BLOCKED`. Never present a proposal as completed work. Use `None`, `Not applicable`, or `Not run` with a reason as appropriate. Repeat the final section for each challenge or recommendation.

```text
COMMAND CENTER HANDOFF
PROJECT:
TASK:
BRANCH:
PULL REQUEST:
STATUS:
FILES CREATED:
FILES MODIFIED:
FILES DELETED:
IMPLEMENTATION SUMMARY:
TESTS EXECUTED:
TEST RESULTS:
SECURITY CONSIDERATIONS:
BREAKING CHANGES:
UNRESOLVED ISSUES:
DECISIONS REQUIRED:
RECOMMENDED NEXT STEP:
MERGE STATUS:

TECHNICAL CHALLENGES AND RECOMMENDATIONS
ISSUE IDENTIFIED:
SEVERITY:
TECHNICAL REASONING:
PROPOSED ALTERNATIVE:
WORK CONTINUED:
COMMAND CENTER APPROVAL REQUIRED:
```
