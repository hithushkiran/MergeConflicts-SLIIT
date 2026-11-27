# Codex working agreement

Implement one explicitly requested block at a time. The supplied plan is `docs/CareContinuity_Implementation_Plan.md`; prefer `docs/IMPLEMENTATION_PLAN.md` if the team deliberately establishes that path later. Read applicable repository instructions, this agreement, the requested block, architecture, and relevant contracts before editing. Inspect the current branch, `git status`, and relevant existing files. Preserve user changes and `docs/Proposal.docx`.

Use the smallest coherent implementation and reuse existing contracts. Install only dependencies needed for the current block, pin working versions, and reuse local installations/caches. For Block 01 use Windows Python 3.13.7, Node 22.19.0, and npm 10.9.3; create `.venv` with `py -3.13 -m venv .venv` in Git Bash. Record any actual environment/version differences. Keep `python project/main.py` supported from the repository root with `.venv` active.

Do not implement future blocks, perform unrelated refactors/upgrades, deploy, commit, or push automatically. Do not launch paid model calls, full evaluation campaigns, large downloads, or lengthy browser exercises without the requested block authorising them. Keep secrets local and ignored. Use synthetic data. Do not give models unrestricted tools or bypass security/integrity checks.

Run the requested focused checks. Fix failures caused by the block without weakening assertions or silently skipping checks. After those checks pass, stop verification unless a new change or unresolved failure requires it. If an external prerequisite blocks a check, record its exact command, error, and smallest next step; avoid repeating unchanged failures. Distinguish implemented, mocked, unexecuted, and blocked work.

Update `docs/BUILD_PROGRESS.md` with exact commands and observed outcomes. Report implemented behaviour, changed files, checks, manual verification, and blockers. Leave changes uncommitted for human review. The user reviews and commits each completed block before starting the next one. Stronger applicable repository instructions and explicit user instructions remain authoritative.
