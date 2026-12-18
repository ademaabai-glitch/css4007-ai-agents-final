# Research Paper Selection — Semester Week 14 (A level)

(This file was completed on 18 December 2026, after the Week 14 window.)

## Title

Beyond Single-Model Injection: A Threat Model and Defense Architecture for Prompt Injection in Multi-Agent Systems

## Authors

Rudrendu Kumar Paul (Boston University) and Sourav Nandy (University of Texas at Austin)

## Original Public Release Date

19 September 2026 (arXiv:2609.22949v1, cs.CR). This is within the allowed window of 22 June - 22 December 2026. TODO: open the arXiv page and check the date in "Submission history" before submitting.

## Paper Link

https://arxiv.org/abs/2609.22949

## Relevance and Technical Contribution

From the abstract: the paper studies prompt injection in multi-agent LLM systems, where messages between agents and shared tools create new attack paths. The authors build a threat model with 14 attack vectors in four categories and test it on a six-agent system that imitates enterprise use. They report that 67% of the agents stay vulnerable to at least one scope violation even when they have system-prompt guardrails, and that indirect injection through tool outputs succeeds in 43% of attempts. They propose four defenses that work below the prompt level: message signing with provenance tracking, boundary sanitization, privilege-scoped tool access and anomaly detection on communication patterns. Together these reduce the aggregate injection success from 31.2% to 4.2% in their tests.

Why it is relevant to ShopBuddy: my agent reads product descriptions, which are untrusted text from shops, and one product contains a hidden instruction to order immediately. The paper's result that prompt-only guardrails are not enough matches the A-level rule "permission checks must be enforced in application code". My project is a single agent, not a multi-agent system, and I do not implement message signing or anomaly detection.

| Idea in the paper | Where it is in my project |
|---|---|
| Boundary sanitization | `src/guard.py` removes instruction-like text from tool results |
| Privilege-scoped tool access | Permission levels `read`, `own_data`, `needs_approval` in `src/tool_registry.py` |
| Defenses below the prompt level | Approval and limits are checked in code, not in the system prompt |
| Indirect injection through tool outputs | Product A1-110 and the test `test_guardrail_1_*` |

## Figure, Algorithm, or Experiment to Explain

TODO: read the whole paper and choose ONE concrete item (for example the experiment on indirect injection through tool outputs, or the comparison of the success rate before and after the four defenses), then describe it here in my own words: the setup, what was measured and what the result means. I have so far read only the abstract. I must also prepare answers about the limitations of the paper (for example, a simulated six-agent system and attacks chosen by the authors).
