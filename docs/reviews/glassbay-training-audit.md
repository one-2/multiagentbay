# GlassBay training-stage candidate review

Screen of the 15 mitigation entries labelled `details.stage = training` in read-only GlassBay `origin/staging` at commit `b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a`. This is not an exhaustive search of unlabelled candidates. A fixed monitor or reward model alone does not establish interacting AI-agent training. These verdicts concern MultiAgentBay's scope, not whether a method is useful elsewhere.

Two methods are already in the catalogue. One additional multi-agent safety-case proposal overlaps an existing method and has no measured outcomes. Twelve records do not establish a distinct interacting-agent training method. No new entries were added. The full-paper-read requirement therefore did not apply to an addition; for borderline cases, the CoT monitoring and safety-case paper bodies were also examined.

| GlassBay entry | Paper | Decision | Reason |
| --- | --- | --- | --- |
| [AI safety via debate](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/ai-safety-via-debate.json) | [Paper](https://arxiv.org/abs/1805.00899) | Already included | Already in the Training catalogue. |
| [Alignment safety case sketch based on debate](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/alignment-safety-case-debate.json) | [Paper](https://arxiv.org/abs/2505.03989) | Multi-agent proposal; excluded | Proposes debate-based training, overlapping the existing debate entry, without a tested implementation or measured outcomes. |
| [Chain-of-thought monitoring for reward hacking](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/cot-monitoring-reward-hacking.json) | [Paper](https://arxiv.org/abs/2503.11926) | Adjacent | A fixed monitor supplies a reward signal to one trained agent; interacting AI agents are not established. |
| [Circuit breakers](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/circuit-breakers.json) | [Paper](https://arxiv.org/abs/2406.04313) | Not multi-agent | Interrupts harmful representations in an individual model. |
| [Constitutional AI](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/constitutional-ai.json) | [Paper](https://arxiv.org/abs/2212.08073) | Not multi-agent | Self-critique and AI preference feedback supervise an assistant, rather than demonstrating interacting trained agents. |
| [Deliberative alignment](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/deliberative-alignment.json) | [Paper](https://arxiv.org/abs/2412.16339) | Not multi-agent | One model learns to reason over safety specifications. |
| [Gradient routing](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/gradient-routing.json) | [Paper](https://arxiv.org/abs/2410.04332) | Not multi-agent | Routes gradients to different parameters during training. |
| [Instruction hierarchy](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/instruction-hierarchy.json) | [Paper](https://arxiv.org/abs/2404.13208) | Not multi-agent | Trains one model to prioritise instructions. |
| [Latent adversarial training](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/latent-adversarial-training.json) | [Paper](https://arxiv.org/abs/2403.05030) | Not multi-agent | Perturbs internal model representations during training. |
| [Prover-verifier games](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/prover-verifier-games.json) | [Paper](https://arxiv.org/abs/2407.13692) | Already included | Already in the Training catalogue. |
| [Scalable agent alignment via reward modelling](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/scalable-agent-alignment-reward-modeling.json) | [Paper](https://arxiv.org/abs/1811.07871) | Not multi-agent | One agent optimises a reward model derived from user feedback. |
| [SecAlign](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/secalign-preference-optimisation.json) | [Paper](https://arxiv.org/abs/2410.05451) | Not multi-agent | Preference optimisation for a single model against prompt injection. |
| [StruQ](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/struq-structured-queries.json) | [Paper](https://arxiv.org/abs/2402.06363) | Not multi-agent | Trains a model to separate instructions from untrusted data. |
| [Tamper-resistant safeguards](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/tamper-resistant-safeguards.json) | [Paper](https://arxiv.org/abs/2408.00761) | Not multi-agent | Safeguards for an individual model against fine-tuning attacks. |
| [Weak-to-strong generalisation](https://github.com/one-2/glassbay/blob/b1f20bebeab3a0f5d14b4ead17b2e5bdd4f2dc4a/catalogs/mitigations/weak-to-strong-generalization.json) | [Paper](https://arxiv.org/abs/2312.09390) | Adjacent | A weaker model supervises a stronger one; interacting agent training is not established. |

## Second screen (issue 99, 2026-12-24)

This screen widens the first one. It covers GlassBay entries and candidates that mention training, RL or fine-tuning together with multi-agent, self-play or debate. The author read the full body of the kept paper and of 4 dropped papers (2505.19591, 2510.05124, 2509.04310, 2508.03905). The author screened 2402.06782, 2305.20076, 2605.08321 and 2510.14401 by abstract, contents and targeted searches only.

| Paper | arXiv | Multi-agent | Decision | Reason |
| --- | --- | --- | --- | --- |
| Training Language Models for Social Deduction with MARL | 2502.06060 | yes | keep | Adds `social-deduction-marl`. Trains agents against a deceiving agent by self-play. |
| MADS | 2510.05124 | yes | drop | Multi-agent self-play to make persuasion data. No safety target, so no Training kind fits. |
| Multi-Agent Collaboration via Evolving Orchestration | 2505.19591 | yes | follow-up | RL-trained orchestrator. Capability target, no safety target. |
| EvoEmo | 2509.04310 | yes | follow-up | Evolves a prompt policy. No weights change. |
| Sotopia-RL | 2508.03905 | no | drop | Trains one agent against a fixed partner. |
| Debating with More Persuasive LLMs | 2402.06782 | yes | drop | Inference-time debate evaluation. |
| LLM Wardens | 2605.08321 | yes | drop | Inference-time oversight, no training. |
| Social Learning and Collective Norm Formation | 2510.14401 | yes | drop | Simulation, no weight training. |
| Decision-Oriented Dialogue | 2305.20076 | yes | drop | Benchmark, no training. |
| Alignment safety case sketch (debate) | 2505.03989 | yes | drop | Proposal; overlaps `ai-safety-via-debate`. |

The pool of strong multi-agent training entries is 1, below the cap of 8.
