# Security, Access Controls & Compliance Standards

## 1. Access Control Lists (ACL)
Every document uploaded to the system is tagged with one or more access roles:
- `engineering`: Technical design docs, architecture diagrams, runbooks, and internal specifications.
- `product`: Roadmaps, feature requirements, and customer research notes.
- `legal`: Compliance guidelines, audits, and contractual agreements.
- `public`: General onboarding documents and corporate knowledge accessible to all employees.

## 2. Pre-Ranking Enforcement
To prevent information leakage across teams, candidate search chunks are filtered by the requester's authenticated ACL groups *prior* to scoring and vector cosine similarity calculations. Chunks outside the user's role permissions are never sent to the LLM context.

## 3. Low-Confidence Hallucination Defense
When user queries cannot be corroborated with high similarity against indexed documents, the AI generation layer triggers a low-confidence guardrail. Rather than extrapolating or guessing, it returns a clear notification that verified documentation is unavailable.
