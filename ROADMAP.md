# Evolving roadmap
Updated 2026-12-16. Approved requirements and proposed ideas are separate.

## Approved / active
| Stage | Requirements | Dependencies | Completion criteria |
|---|---|---|---|
| RC23 delivered | FLEURS dependency and interpreter isolation | RC22 failure log | Source committed, installer built and published (done); owner acceptance pending |
| Next RC (number provisional) | Diagnose remaining optional installation failures; repair only evidenced causes, preserve resumability, existing resources, CPU/GPU selection and accurate completion reporting | Latest owner installation log and current provisioning source | Each confirmed failure mapped to source fix, commit/push, versioned installer and manifest delivered; owner runtime acceptance separate |
| Installer acceptance | Correct component/voice accounting, exact licensed reference hashes, safe repair and no destructive changes | Owner runs installer on intended machine | Owner confirms results; unresolved failures remain open |
| Connection/update acceptance | Authenticated MCP negotiation, relay diagnostics, trusted release manifest, preserved in-place updates and rollback | Owner-configured endpoints and credentials | Owner confirms actual workflow; never expose credentials |
| Ongoing continuity | Maintain handoff/progress/roadmap/changelog throughout work | Every change | Accurate checkpoint committed and pushed; next task explicit |

Existing requirements: standalone media studio, bilingual UI, modular optional engines, hardware-safe provisioning, no automatic driver installs, preserve private media and account state. See README, AGENTS and architecture. Owner constraints: no optional tests, dry runs, GitHub Actions or automatic launch.

## Research / unresolved evidence
Obtain exact remaining RC22 failure messages and dependency context; investigate FLEURS hash mismatch only if owner reports it after RC23. Hardware/VM storage issue root cause unconfirmed (RC14 evidence); do not assume GPU fault. Full Linux optional engine portability remains unverified.

## Proposed future ideas (not approved implementation)
Improve portable optional-engine packaging, richer offline repair diagnostics and reproducible component manifests; evaluate only after current installation failures and owner acceptance. Add new user ideas here with approval status, dependencies and acceptance criteria rather than losing them between chats.
