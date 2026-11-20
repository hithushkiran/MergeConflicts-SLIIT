# CareContinuity workflow

Status: planned implementation for the hackathon MVP.

## User workflow

1. Load a declared pathology scenario and human-defined policies.
2. Run the normal order-to-result task and record baseline assertions.
3. Introduce a controlled incident inside the isolated demonstration stack.
4. Collect logs, account permissions, service dependencies, and workflow traces.
5. Run security and workflow investigation; preserve uncertainties.
6. Construct a candidate action sequence with preconditions, expected effects, and recovery steps.
7. Validate the action schema and permissions in the restricted broker.
8. Execute the candidate in a separate copy of the declared environment.
9. Run independent security and clinical-workflow tests.
10. Return failed checks to the responsible agent for investigation or revision. Escalate unresolved or infeasible cases rather than invent a valid outcome.
11. Present the exact plan revision, state revision, evidence, and remaining risks for operator approval.
12. Apply approved actions to the demonstration stack and rerun assertions.
13. Export the case trace, actual outcomes, cost, and configuration history.

## Agent coordination

The security investigator and clinical workflow analyst inspect evidence independently and exchange findings through shared, typed case state. The response planner uses both outputs. The verification agent calls an independent test runner and returns concrete failure details. The coordinator enforces call, time, and revision limits.

State includes case and revision identifiers, observations, incident scope, configured policy, dependencies, candidates, test results, validation errors, remaining risks, and approval status. Every message links to a source observation or executable check where applicable.

## Execution boundaries

- All incident traffic and changes are restricted to explicitly configured local test stacks.
- Clinical priorities and permitted degraded modes are human-defined.
- Agents cannot alter evaluation assertions, incident ground truth, action permissions, or scoring.
- Approval is invalid if the plan or scenario revision changes.
- Serialise mutations per case and record action outcomes before retrying.
- On failure, preserve required restrictions and use a reviewed restrictive recovery state or request manual intervention.

## Evaluation workflow

Create six development scenarios and a distinct held-out suite of 24 variants across eight incident families. Give the single-agent baseline the same model, information, tools, aggregate budget, and opportunity to inspect and revise. Reset environments and replay comparable schedules. Run three AI repetitions per case if budget permits. Assess human performance on a smaller, documented subset and report actual experience and sample sizes.

The independent runner will check containment, authorised task completion, patient/order matching, result values and units, duplicates, stale messages, access controls, and approval compliance. Report failures, infeasible cases, timing, cost, and variability.
