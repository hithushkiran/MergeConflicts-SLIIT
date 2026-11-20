# CareContinuity project details

## Status

This repository currently contains a proposal, architecture diagram, workflow plan, submission checklist, and a status-only Python entry point. The agent runtime, services, action broker, test environment, benchmark runner, interface, and demonstration video are **planned and not yet implemented**.

## Objectives

Build and evaluate a bounded multi-agent process for hospital pathology incident planning. The system will test candidate containment and recovery actions against security requirements and authorised order-to-result workflows, revise failed plans, and require operator approval before changes to the demonstration stack.

## Planned capabilities

- Four specialist agents with typed communication and shared case state.
- Evidence inspection through logs, permissions, configuration and workflow traces.
- Separate candidate-test and demonstration environments.
- Restricted, auditable infrastructure actions and revision-bound approval.
- Independent containment, workflow, integrity, and permission assertions.
- Reproducible playbook, single-agent, multi-agent, and human comparisons.

## AI tools and models disclosure

| Tool or model | Use | Status |
| --- | --- | --- |
| ChatGPT and Codex assistant | Research, design discussion, drafting the proposal and supporting documents, and authoring document-generation/scaffold code | Used during preparation |
| Project inference model | Tool-using agent execution and single-agent comparison | Not selected or evaluated yet; record the exact provider and model ID before use |
| Additional coding assistants or model services | Any subsequent implementation assistance | Add each actual tool/model when used |

The exact provider model identifier for authoring assistance was not recorded in the generated materials. The team should add the identifier displayed in its authoring tools where available. The project must not report an unverified model identifier or benchmark result.

## Planned third-party components

Python, React, FastAPI or an equivalent Python HTTP API framework, LangGraph, Pydantic, HAPI FHIR, Synthea, Docker Compose, and a test framework are planned. No project inference run or model training has occurred. Confirm the components actually adopted, record versions and licences, and remove unused entries before the MVP submission.

Use the official NHS pathology architecture as a reference for a declared subset of communications. It does not endorse this project or establish that the modelled workflow is clinically validated. Source links are in `docs/Proposal.docx`.

## Data and scope

Use synthetic patient records and simulated laboratory measurements. The incident emulator produces controlled suspicious requests and failures without deploying ransomware. Actual software services and policy enforcement must execute in the completed MVP. No production hospital connection or medical-device control is included.

All hospital partnerships, practitioner interviews, performance gains, and financial benefits remain unvalidated unless the team records supporting evidence later. Separate implemented features from planned ones in every demonstration.

## Reproducibility and security

Record scenario seeds, stack versions, model settings, budgets, actual usage costs, plan revisions, tool outcomes, assertions, approvals, and raw benchmark outputs. Store secrets in environment variables or an appropriate local configuration excluded from Git. Never commit tokens, passwords, or confidential organiser materials. Maintain current organiser access throughout the competition.

## Outstanding Phase 1 work

Implement the running workflow and agent team; complete independent tests and comparisons; collect input/output samples and logs; document clean setup; and record `project-demo.mp4` in the required format. The proposal defines the milestones and acceptance criteria.
