# CareContinuity

Multi-agent containment and recovery planning for hospital pathology systems.

**Status: proposal submission and repository scaffold. The MVP is not implemented yet.**

Selected domain: **Cybersecurity**, applied to healthcare operational continuity.

## Problem and proposed solution

Restricting a suspected system or account during a hospital IT incident can also interrupt authorised pathology orders and results. CareContinuity will investigate security evidence and workflow dependencies, propose a bounded response, test it in a separate environment, and request human approval before changing the demonstration environment.

The planned agent team comprises a security investigator, clinical workflow analyst, response planner, and verification agent. The verification loop will test both containment and correct completion of authorised workflows. Clinical priorities will be supplied by humans.

## Proposal and supporting documents

- [Project proposal](docs/Proposal.docx)
- [Workflow](docs/Workflow.md)
- [Project details and AI disclosure](docs/PROJECT_DETAILS.md)
- [Architecture diagram](docs/architecture.png)
- [Submission checklist](SUBMISSION_STEPS.md)

## Implementation plan

The MVP will use a React interface, a Python API and agent coordinator, local pathology and integration services, a HAPI FHIR server, synthetic records, an isolated test stack, and a restricted action broker. Exact dependency versions and the inference model identifier will be recorded when selected and pinned before benchmarking.

The planned comparisons are a conventional playbook, a capable single AI agent, the multi-agent system, and documented human performance. Metrics cover containment, workflow continuity, data integrity, response time, operating cost, and safe escalation.

## Running the current scaffold

`python project/main.py` prints the proposal-stage status. It does not start a functioning product or execute any infrastructure action. Runtime installation and application commands will be added with the implementation.

## Submission milestones

- Proposal: 20 November 2026, 11:59 PM, as `docs/Proposal.docx` (maximum 10 pages).
- Phase 1 MVP and project plan: 29 November 2026, 11:59 PM.
- Finalist feature development and presentation: 7 December 2026.

The implementation and 5 to 10 minute `project-demo.mp4` remain outstanding. No empty or simulated video file is included.

## Handling credentials and data

Use synthetic patients and permitted public sources. Keep secrets outside version control. Do not upload confidential organiser materials to public repositories or unauthorised services. Declare all reused components and AI tools in `docs/PROJECT_DETAILS.md`.
