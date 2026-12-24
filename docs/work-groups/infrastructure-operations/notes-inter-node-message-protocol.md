# Notes on the Inter-node Message Protocol


| Field       | Value               |
| :---------- | :------------------ |
| Status      | Misc. Notes         |
| Confidence  | Medium (2/5)        |
| Created     | December 17, 2026   |
| Last Update | December 17, 2026   |

These notes gather together comments that were made as part of several M0-M2 issues on defining the requirements, messages, etc. for communications between sovereign nodes during consortium training, including post training. Specifically, [#282](https://github.com/The-AI-Alliance/tapestry/issues/282) (for M1) and [#126](https://github.com/The-AI-Alliance/tapestry/issues/126) (originally for M0 and now under M2). The notes here "lightly" edit the content in those issues.

These ideas will be distilled into requirements, design points, and implementation artifacts. As always, we should go define the requirements and implement them in an incremental and iterative manner, e.g., building a minimally sufficient implementation for the first version (during M2?), based on essential needs for consortium training.

See also [Signed contribution manifests](signed-contribution-manifests.md), for model-update admission, which will be part of the capabilities required.

## From #282

* [#282](https://github.com/The-AI-Alliance/tapestry/issues/282)

### The Issue Description

We expect sovereign nodes to run their own stack, rather than all nodes running identical stacks. This task is to define how they should interoperate, specifically for consortium training (signalling, exchanging weight updates, etc.).

Specifically, the initial goal is to ensure successful interoperability between sovereign nodes running the [Flower](https://github.com/flwrlabs/flower) and [Slakshna](https://github.com/dcll-iiitd/Slakshna) stacks, collaborating together to do CT.

Some considerations:

* **Interop should proceed in stages.** It will be easier if the same training engine, e.g., PyTorch, and RL frameworks are used, if the same GPU architecture is used, etc. The same model architecture, parameter size, and hyperparameter set can be assumed. What else needs to be the same across nodes?
* **What testing is required to verify correctness?** For example, perhaps we should test that identical weight updates are produced by the different stacks if all stochasticity is removed (e.g., `temperature = 0`) for the experiment.
* **What "acceptance testing" should we define?** E.g., for new nodes/stacks that want to join?

### Comparing Slakshna and Flower

[@bapichatterjee](https://github.com/bapichatterjee) added this comment:

[@deanwampler](https://github.com/deanwampler), this is a good point to discuss. In principle, both the Flower and Slakshna stacks are modular frameworks based on the principle that the local training should be (almost) decoupled from the federated communication. Although in Slakshna, when needed, we pack the aggregation algorithm according to the local update method for good reasons, we have results to show that the aggregation hyperparameters depend on the local hyperparameters and they work the best when put in tandem.

Both frameworks, as well as almost every other framework, should align with any other intra-node training framework for large model training (DeepSpeed, NeMo, [Bhaskera](https://github.com/dcll-iiitd/Bhaskera), which is the intra-node [ray](https://ray.io)-orchestration-based training framework that Slakshna uses). However, there is one core issue: they differ at the communication layer. More specifically, Flower's gRPC (HTTP/2 over TCP) suits cloud orchestration (to the extent that I understand it): mature tooling, typed Protobuf schemas, and simple deployment around a reachable central server. Slakshna's Iroh QUIC runs over UDP, avoiding TCP head-of-line blocking, and adds NAT hole-punching with relay fallback plus Ed25519 key-addressed peers, enabling serverless, firewall-crossing P2P gossip.

In terms of deployment, Flower works only if every client can reach one publicly addressable server over TCP. Slakshna combines hole-punching, relay fallback, and DHT/mDNS discovery, and, for strict firewalls that block even relays, supports Playit.gg tunnels without root access, all end-to-end encrypted. When considering deployment across disparate setups with varying firewalls, Slakshna has already identified and addressed the problems.

To address the interoperability, they differ in transport (gRPC vs. Iroh QUIC gossip), topology (central server with rounds vs. serverless peers), and update format (Flower's dense parameters vs. Slakshna's sparsified, compressed deltas with trust weighting), so a Flower client can't join a Slakshna swarm directly. However, we can have a possible solution in the form of a Flower server and a Slakshna peer:

- Flower clients train and send updates to the bridge, which aggregates them.
- The bridge sparsifies the aggregate, applies DP, and gossips it as one Slakshna delta.
- It pulls Slakshna's aggregated model back and pushes it to Flower clients as the next global model.

For this, we would need the same LoRA configuration for PEFT. Slakshna will then score the whole Flower cohort as a single peer, so its trust weight covers everyone behind the bridge. Flower rounds would then need to fit Slakshna's epoch and sync deadline. In essence, we would need to do extra work to ensure interoperability. Rest should hopefully be OK for local training.

### Are Weight Updates with Temparture = 0 Really Deterministic?

[@luzanikita](https://github.com/luzanikita) commented on whether or not weight updates will be equal when the temperature is zero:

On the determinism point: bit-identical updates across stacks are unlikely even at temperature 0, since floating-point reduction order and kernel implementations differ across frameworks and GPUs. Suggest replacing exact-match with tolerance-based functional equivalence.

One concrete option for acceptance testing: TOPLOC ([arXiv:2501.16007](https://arxiv.org/abs/2501.16007)) uses locality-sensitive hashing of top-k intermediate activations to verify that a model and precision configuration match, while staying robust to hardware nondeterminism. For initial implementations, nodes could run a fixed probe set after each aggregation round and compare TOPLOC fingerprints, which would detect divergent model state or unauthorized precision or architecture changes.

Caveat: this verifies model state, not the submitted weight updates themselves. Verifying updates (against poisoning or free-riding) is a separate problem, and I'm happy to draft a threat-model-based acceptance checklist for that.

[@rybrennan](https://github.com/rybrennan) replied:

@luzanikita [TOPLOC](https://arxiv.org/abs/2501.16007) fits acceptance testing well. Your caveat, that it verifies model state and not the submitted updates, is next to where my work sits: **a node running the right model whose behavior has started to drift**, say because its local data went bad while its updates still look fine. TOPLOC's own limitations section (6.5) says slight gradient updates are much harder to detect. Both checks could share one probe battery.

The [validator README](https://github.com/The-AI-Alliance/tapestry/blob/main/contrib/build4me2-contribution-validator/README.md#what-it-is-and-is-not) names the same gap: its checks `do not detect... subtle drift.` [#274](https://github.com/The-AI-Alliance/tapestry/issues/274) is a related calibration problem: one magnitude limit can't be tight enough for the slow-moving embedding without rejecting healthy updates elsewhere, and it suggests setting thresholds from recorded rounds, which is how mine are set.

#### How it works

Score a small fixed probe set with each node's post-training model, then compare each node to the consensus of the others (see [`loo_consensus` in `detect.py` in the `telltale` project](https://github.com/rybrennan/telltale/blob/12cd5934b0c5c8c8b0cf3f447a01850f868518bc/telltale/detect.py#L63-L80)) and to its own earlier rounds (_CUSUM_, implemented by [this `cusum` method](https://github.com/rybrennan/telltale/blob/12cd5934b0c5c8c8b0cf3f447a01850f868518bc/telltale/detect.py#L251-L332), a running total of how far a node has moved from its own baseline). I set thresholds on healthy runs and measured false alarms on healthy runs they hadn't seen.

#### What I measured

([figures and tables](https://github.com/rybrennan/telltale#the-evidence-in-five-figures); 10 simulated nodes, 3 seeds, image and acoustic classifiers):

- On images, fleet accuracy missed all 90 injected faults (largest move: 0.35 points). On the acoustic data it was too noisy to tell either way.
- On images under moderate skew, slow blur and bias drift were flagged 4–7 rounds after onset at 2.0% false alarms per node-round. On the acoustic data detection came later (10–12 rounds) at 2.3%.

#### Limits

- It misses gain drift on images (it caught it on the acoustic data) and does poorly with very uneven data. I've only run it with up to 10 nodes and haven't tried it on an LM.
- CUSUM can't fire until about round 15 in my setup, and the peer comparison needs more than two or three nodes. At M0 scale (two sovereign nodes) I'd start simpler: each node's probe loss against the base model's, which should work from round one (untested).

#### For Tapestry

The coordinator already receives each node's [full weights](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/src/tapestry/training/consortium/node.py#L72), so it can run the battery itself instead of trusting node-reported scores, at one forward pass per node per round. I'd add it under [`contrib/`](https://github.com/The-AI-Alliance/tapestry/tree/1e7ed5d0d414aaaa079c302f3c8503040588f35d/contrib) the way @build4me2's [`ValidatingConsortiumCoordinator`](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/contrib/build4me2-contribution-validator/contribution_validator/gate.py#L50) is. Its `run_round` [validates each contribution](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/contrib/build4me2-contribution-validator/contribution_validator/gate.py#L99-L100), then [passes the scores to the policy](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/contrib/build4me2-contribution-validator/contribution_validator/gate.py#L114-L116). The probe battery would run between those two steps, and a flagged node's score would go in as 0, so `ContributionPolicy` [drops it](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/src/tapestry/training/consortium/policy.py#L44) with no new filter. Healthy nodes keep their [self-declared](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/src/tapestry/training/consortium/node.py#L73) scores. Drift rejections would be kept apart from policy rejections, the way [`GateRoundSummary`](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/contrib/build4me2-contribution-validator/contribution_validator/gate.py#L31-L39) does for validation.

Code is MIT at [`rybrennan/telltale`](https://github.com/rybrennan/telltale) (Flower strategy: [`IntegrityFedAvg`](https://github.com/rybrennan/telltale/blob/12cd5934b0c5c8c8b0cf3f447a01850f868518bc/telltale/integrations/flower.py#L71)).

I'm happy to start with a small PoC against [`TinyCausalModel`](https://github.com/The-AI-Alliance/tapestry/blob/1e7ed5d0d414aaaa079c302f3c8503040588f35d/src/tapestry/training/consortium/model.py#L9).

_Edit 2026-10-17: the false-alarm rates above were divided by rounds where the CUSUM cannot yet fire, which understated them by a quarter; corrected here and in the telltale README ([commit 78d8d46](https://github.com/rybrennan/telltale/commit/78d8d46941569f0cafdf32f3f4ba9f80afef2fdb)). Detection results are unchanged._


## From #126

* [#126](https://github.com/The-AI-Alliance/tapestry/issues/126)

### The Communications Layer

[@NovusEdge](https://github.com/NovusEdge), who has a systems architecture background commented on the communications layer, since this ties into [#114](https://github.com/The-AI-Alliance/tapestry/issues/114), about the setup central node infrastructure for M2 consortium learning.

#### Recommendations for the initial setup

Use a hub-and-spoke model with [Flower](https://flower.ai/) or [OpenDiLoCo](https://github.com/PrimeIntellect-ai/OpenDiLoCo). Both already handle transport, auth, and aggregation. There is no need to reinvent these. Use gRPC streaming underneath, chunked transfer for GB-scale weights, and mTLS for auth.

#### P2P

For 2-3 nodes, it's complexity without payoff. Mesh scales O(n²), coordination gets messier. Worth revisiting if we outgrow hub-and-spoke or the coordinator becomes a bottleneck.

#### Coordinator trust

Hub-and-spoke is simpler but it concentrates risk in the coordinator. This is probably fine initially, with trusted parties. At scale with real sovereign nodes, "who controls the coordinator" becomes the central governance question. Might need to look at secure aggregation (coordinator can merge without seeing individual contributions) or rotating coordinator roles. Something to keep in mind even if we punt for now.

#### Open questions

1. Any security/egress constraints from sovereign nodes that would block hub-and-spoke?
2. Has anyone evaluated Flower vs OpenDiLoCo for this use case?

Would be good to discuss this more in depth, I think there's some edges we can smooth out here.

### Partial Answer to Question #2 in the Previous Section

[@jneums](https://github.com/jneums) replied with a partial answer to open question 2:

We have now evaluated the **Flower half** for [#70](https://github.com/The-AI-Alliance/tapestry/issues/70) — a transport spike moving the epic's actual payload (2B params, 4 GB fp16 each way) through a SuperLink over a real WAN (~100 ms RTT, two vast.ai datacenters). The full data and code are in [`contrib/jneums-flower-wan-spike/`](https://github.com/The-AI-Alliance/tapestry/tree/main/contrib/jneums-flower-wan-spike); A summary was added to [#70](https://github.com/The-AI-Alliance/tapestry/issues/70#issuecomment-4874068828).

#### What it says for this ticket

- **Transport is a non-issue at this scale.** Stock `flwr` 1.32 moves the 2B payload in **~10 minutes per round**, within ~15% of raw single-stream TCP in both directions, no tuning.
- **On your question 1 (egress constraints):** Flower's topology is hub-and-spoke with **outbound-only connections from the sovereign side** — the `SuperNode` dials the central SuperLink; no inbound listener at sovereign sites. That should be compatible with strict ingress policies by default. TLS + `SuperNode` auth are built in (the spike ran `--insecure`; a real deployment wouldn't).
- **Protocols, concretely:** gRPC/HTTP-2 underneath, weights chunked into ~5 MB objects through the SuperLink's object store — matching your assumptions, now with measurements behind them.

Still open on question 2: nobody has run the equivalent evaluation for OpenDiLoCo, so the comparison half remains. One operational note for whoever designs node supervision: if the SuperLink is unreachable for long, the `SuperNode` exits rather than retrying forever — sovereign nodes need a process supervisor (`systemd` or similar).

### NovusEdge Reply

@NovusEdge replied:

@jneums nice, actual numbers finally.

10 min/round untuned is better than I expected honestly. And outbound-only from sovereign nodes solves the firewall question I had, that's clean.

One thing worth noting for the [#114](https://github.com/The-AI-Alliance/tapestry/issues/114) runbook: that `SuperNode` exit-on-disconnect behavior means we need a process supervisor with backoff, otherwise crash loop city if SuperLink goes down for maintenance.

OpenDiLoCo comparison still open if anyone wants to pick it up, but Flower looks solid enough for initial deployments, TBH.

### Dean Wampler Update

[@deanwampler](https://github.com/deanwampler) commented:

It is likely that initial deployments will still have a "hybrid" stack arrangement with BharatGen's Slakshana stack and Flower Labs stack. Each stack already defines many of the details required, so I anticipate this task will explore several topics. I suggest them here as check box items, but let's create a sub-issue under a suitable epic issue (maybe this one?) for the tasks we actually do.

- [ ] For Slakshana, determine what features are missing that are required for consortium training, including any of the items discussed above in this issue. (Create a separate issue to implement them!)
- [ ] For Flower Labs, determine what features are missing that are required for consortium training, including any of the items discussed above in this issue. (Create a separate issue to implement them!)
- [ ] Design and implementation interoperability between nodes and "sub-clusters" of nodes using both stacks.

### NovusEdge Reply

@NovusEdge replied:

Heya! :3 (catching up on the M1 checklist), did a pass through the WAN spike findings + TAP docs to see what's missing from Flower for consortium training.

#### The critical stuff

- **Coordinator resilience:** `SuperNode` just exits if SuperLink is unreachable. No retry, no backoff. For multi-day runs we'd need a process supervisor or wrapper with backoff logic. Ties into #114.

- **State persistence:** `LinkState` defaults to in-memory SQLite. Spike didn't test what happens on coordinator crash mid-round. Needs verification + probably Postgres backend.

- **Membership management:** `FederationManager` is NoOp in open-source Flower. M0 with 2 known nodes is fine, but subsequent milestones with governance-controlled admission (per TAP-011) needs actual join/leave/eject logic.

- **Straggler handling:** `FedAvg` is a sync barrier, slowest node gates each round. Spike was N=1 so never hit this. Heterogeneous consortium needs timeout/partial aggregation policy.

#### Important but not blocking

- Sync cadence ceiling (~0.5 Gbit/s on the serialization path): fine for DiLoCo-cadence, but worth documenting as a constraint
- Telemetry enabled by default (egress to flower.ai): deployment checklist item
- Path-quality variance (10min vs 1.5h on degraded links): the lookahead patch helps, worth recommending

#### For the Slakshana interop design

A few questions for the BharatGen team: does Slakshana use gRPC/Flower-compatible transport or something else? Who holds aggregation authority in hybrid mode? Same weight format (safetensors/HF)?

I'm down to file sub-issues for any of these if that's useful.
