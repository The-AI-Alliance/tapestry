# Contribution Categories and Credit Requirements

| Field       | Value             |
| :---------- | :---------------- |
| Status      | Draft             |
| Confidence  | Medium (3/5)      |
| Created     | December 14, 2026 |
| Last Update | December 15, 2026 |


This is a first draft of the "Contribution categories and credit/accounting requirements" that the [Governance & Participation README](README.md) lists as an early deliverable (issue [#326](https://github.com/The-AI-Alliance/tapestry/issues/326)). It answers three questions:

1. What counts as a contribution to Tapestry?
2. What should be written down about each one?
3. How do we give people credit without letting the biggest contributors take over?

It's a starting point for the work group to change. It says what's needed, not which tools to use. The proposed rules are numbered GP-1 to GP-11 ("GP" for Governance & Participation).

No other document covers this yet. The [Data Governance Requirements](../data-governance/data-governance-requirements.md) leave "contribution credit or benefit-sharing policy" out of scope, Tapestry's [VISION](../../strategic-plan/VISION.md) document assigns contribution credit to this work group, and Tapestry's list of [pain points](../../architecture/2-pain-points.md) names the problem: "Contribution without credit or governance".

## The Short Version

- **Write down every contribution** (data, computing power, code, testing, and governance work) with the same short list of facts. Most of these facts are already recorded, or planned to be, somewhere in Tapestry.
- **Credit can grow with the size of a contribution. Votes, seats, and how much a Member's training counts can't grow the same way.** Each organization's share is capped, every Member keeps a voice, and the caps still work when some Members drop out.
- **Don't score how "valuable" each dataset is yet.** Today's methods give unreliable answers, and none of the similar projects reviewed below uses them for credit or votes.
- **Set up the record before new nodes join** Tapestry's shared training.

## Key Terms

Tapestry terms, from the [Glossary](../../reference/glossary.md):

- **Member:** an organization in the consortium, such as a national lab or research institution. A Member runs one or more **nodes**: the computers where its data stays under its control.
- **Shared Base:** the common model that Members train together.
- **Training rounds and model updates:** training happens in rounds. In each round, Members train the Shared Base further on their own data (this is called Contributed CPT, for continued pre-training) and send back the changes, called a **model update**. Updates can be rejected if they fail quality or security checks.
- **Coordinator:** the role that collects the model updates and combines them into the next version of the Shared Base.

Terms used in this draft:

- **Credit:** recognition that someone made a contribution, and of what kind.
- **Accounting:** the record behind credit: who contributed what, when, on what terms, and where it was used.
- **Influence:** any say over the Shared Base or over decisions, such as votes, seats, or merge weight.
- **Merge weight:** how much one Member's model update counts when the coordinator combines the updates.
- **Capture:** one party gaining enough influence to steer Tapestry on its own.

The main idea is that credit and influence are different things. Credit can grow with the size of a contribution. Influence must not grow in step with it, or the biggest contributor can capture the project. Tapestry's [design goals](../../architecture/4-design-goals.md) name this exact tension, between making participation worthwhile and preventing capture, and resolve it "with influence caps and minimum thresholds". So this draft reads Tapestry's stated benefit "Governance rights proportional to contribution" ([value propositions](../../architecture/3-value-propositions.md)) as subject to those caps.

## Scope

This draft covers:

- The types of contribution and what to record for each.
- How credit is given and shown.
- Rules that stop credit from turning into control. Tapestry's anti-capture design goal ([DG3](../../architecture/4-design-goals.md)) asks for "Governance caps on influence concentration".
- What happens to credit when a record is corrected, data is withdrawn, or a contributor leaves.

It doesn't cover:

- **How model updates are weighted when they're combined.** That belongs to [Base Model Training](../base-model-training/README.md), and the decision rests with consortium governance ([TAP-011](../../architecture/decisions/adr-011-central-node-infrastructure.md)). Three of Tapestry's [open questions](../../architecture/open-questions.md) (G2, G3, G7) are about it. This draft only asks that whatever method is chosen stays under the cap in GP-5.
- **Data rights, licenses, consent, and how each dataset may take part in training.** Those belong to Data Governance.
- **Building the record-keeping system.** That belongs to [Infrastructure & Operations](../infrastructure-operations/README.md).
- **Payments, revenue sharing, and other consortium economics.** Tapestry's decision on what is shared openly and what each member keeps ([TAP-010](../../architecture/decisions/adr-010-open-commons-sovereign-assets.md)) leaves these open.
- **Voting rules and the process for escalating disputes.** Those belong in this group's separate operating-model document. This draft only sets the limits they must respect.

## Contribution Types

There are five types of contribution. Most already have a record in Tapestry, or one is planned. The last column shows what's still missing for credit.

| Type | Examples | Existing or planned record | What's still missing |
| :--- | :--- | :--- | :--- |
| Data | Datasets, cultural data, cleaning, labeling, translation | The dataset record in the [Data Management Requirements](../data-governance/data-management-requirements.md) (owner, source, history, rights, version). Data Governance requires a responsible steward for every dataset ([Data Governance rule DG:11](../data-governance/data-governance-requirements.md)). | Who contributed it, which may be different from the steward. (Attribution terms already sit in the rights field.) |
| Compute | Model updates from training inside the shared rounds, hosting, computing time | [Signed contribution manifests](../infrastructure-operations/signed-contribution-manifests.md): a signed receipt for each model update (which node, which round, which base model, a fingerprint of the update, a quality score, and how many training tokens, the small chunks of text a model learns from, it used) | A saved copy of each receipt, the merge weight the update received, and computing given outside training rounds, such as hosting |
| Engineering | Code, documentation, infrastructure, code review | Git history (the record of every code change, each signed off by its author under the [Developer Certificate of Origin](../../../CONTRIBUTING.md)), the contributions table in `contrib/README.md`, and code reviews | A contributors list for each release and paper |
| Evaluation | Benchmarks, test runs, red-teaming (trying to make the model fail), test reports | Benchmark and test records in the [Evaluation Gate Schema](../evaluation-certification/evaluation-gate-schema.md) | Who wrote each benchmark, linked to the dataset record that says how the benchmark may be used |
| Governance | Leading a work group, drafting or reviewing documents, recording decisions | Issues, pull requests, and decision logs ([DG8](../../architecture/4-design-goals.md)) | Each person's role, term, and what they led |

These types are not the same as Data Governance's four data categories (Open, Restricted, Local-only, Participant-private). Those cover where raw data may go and who can see its details. A data contribution has a type and one or more categories.

[CONTRIBUTING](../../../CONTRIBUTING.md) also lists "people" and "funding" for organizations that join through a Letter of Intent. Staff time counts under whatever work the staff do. Funding is a harder call (see the first open decision at the end). Either way, credit is for what's actually delivered, not what's promised.

## What to Record for Each Contribution

Each credit record holds:

- **A unique ID** for the record.
- **Who contributed:** a Member, an individual, or a community. One model update can credit one party for the data and another for the computing.
- **How they want to be named in public:** legal name, username, community name, or withheld (not shown publicly).
- **What was contributed,** as a pointer: a dataset ID, a receipt, a code commit, or a benchmark ID. If the source is confidential, an anonymous code (such as a hash) is enough.
- **When:** the date or training round, and later the model releases that include it.
- **The terms:** for data and benchmarks, a pointer to their existing rights and allowed-use fields; for work given to Tapestry's shared open commons ([TAP-010](../../architecture/decisions/adr-010-open-commons-sovereign-assets.md)), the project license. A credit record never adds new restrictions.
- **Who may see the record,** using one of the disclosure levels proposed in TAP-010, such as Public or Consortium-confidential.
- **Who wrote the record,** and whether the contributor has confirmed it.
- **Status:** active; corrected (replaced by a newer record); withdrawn (no new use, under Data Governance rule DG:15); or revoked (a community took its data back, under Tapestry's product plan, DR-4).

A missing fact delays the credit record, not the contribution itself. If a fact doesn't apply, the record says why.

## Requirement Summary (Draft)

> [!NOTE]
> The "Traces to" column links each rule to the Tapestry goal or problem it supports: DG is a [design goal](../../architecture/4-design-goals.md), CP and SC are [pain points](../../architecture/2-pain-points.md), G is an [open question](../../architecture/open-questions.md) (the PRD numbers its goals G1, G2, and so on too, but those are different), OS-3 and GR-3 are requirements in the [PRD](../../strategic-plan/PRD.md) (Tapestry's product plan), and TAP is an architecture decision.

| ID | Rule | Why | Traces to |
| :-- | :-- | :-- | :-- |
| GP-1 | Record every contribution, using the list above. | Credit that isn't written down depends on who knows whom. Tapestry wants credit that is "structural, not reputational". | CP1, DG5, DG8 |
| GP-2 | Build credit from records Tapestry already keeps or has planned (dataset records, signed receipts, test records, git history), not a separate log. | One source of truth. | DG8 |
| GP-3 | Make it possible to credit a contribution without revealing a confidential dataset's identity or contents. | TAP-010 lets participants keep their data and sources confidential. | TAP-010, [anti-capture principle](../../governance/anti-capture-principle.md) |
| GP-4 | Keep credit separate from influence. Credit can grow with contribution; votes, seats, and merge weight must not grow in step with data, computing, or funding. | Tapestry's [Architectural Options](../../architecture/5-architectural-options.md) (Decision 8) call weighting by amount of data a "Direct capture vector". | DG3, DG5 |
| GP-5 | Cap the share of any vote, seat count, or round's merge weight that one Member and its related organizations can hold. Give every Member a minimum voice in governance decisions (not a guaranteed share of merge weight). The caps must still hold when some Members are absent or their updates are rejected. | Otherwise a cap can be broken when Members drop out (see point 4 in the section on rewarding big contributors, and issue [#275](https://github.com/The-AI-Alliance/tapestry/issues/275)). | DG3 |
| GP-6 | Record each round's merge weights, with the inputs behind them, and show each Member at least its own. | Answers part of open question G6, which notes the trade-off: being open about weights builds trust, but could help a Member game the weighting. That risk still needs review. TAP-011 already plans to log the "weighting inputs". | DG8, G6 |
| GP-7 | Never delete or overwrite records (append-only). A correction is a new record that points to the old one. A Member that leaves keeps its past credit, and nothing new is added for it. Withdrawn or revoked data gets a new record that says so. | This matches the Data Management rule that records are only ever added to, with corrections as new entries, and Tapestry's rule that a node may disconnect "without penalty". | DG8, G5 |
| GP-8 | Credit individuals and communities, not just Members, under the name they choose, and let them switch to withheld later without deleting the record. | Tapestry's product plan says the community contribution process "must not require institutional affiliation or formal partnership." | OS-3, SC2 |
| GP-9 | Publish what each type of contribution is credited for, and apply it the same way to everyone. | Tapestry wants its certification to be "standards-based, not relationship-based". Credit should meet the same bar. | DG5 |
| GP-10 | Let any contributor challenge a missing or wrong record. The group's process for escalating disputes decides, not the coordinator, and the decision goes in the public decision log, at the record's disclosure level. | The Data Management Requirements give this group dispute handling. TAP-011 says the coordinator is "not a control point". The PRD requires a public decision log. | DG3, DG8, GR-3 |
| GP-11 | For each Shared Base release, produce a contributors list from the record, grouped by type, so release notes and papers can cite it. | Credit nobody sees doesn't help a contributor show their board or funder what they did. | CP1, DG5 |

## What Other Projects Do

| Project | How it handles credit and control | What Tapestry can learn |
| :-- | :-- | :-- |
| [Nagoya Protocol](https://www.cbd.int/abs/), an international treaty on sharing the benefits of genetic resources | Terms are agreed and "set out in writing" ([Art. 6](https://www.cbd.int/abs/text/articles/?sec=abs-06)). Benefits go to the provider ([Art. 5](https://www.cbd.int/abs/text/articles/?sec=abs-05)) and don't have to be money; "social recognition" counts ([Annex](https://www.cbd.int/abs/text/articles/?sec=abs-37)). Each permit carries the same short list of facts ([Art. 17](https://www.cbd.int/abs/text/articles/?sec=abs-17)). It covers genetic resources only ([Art. 3](https://www.cbd.int/abs/text/articles/?sec=abs-03)) and has 143 Parties (countries and the EU) as of December 13, 2026, not including the United States or Canada ([list](https://www.cbd.int/abs/nagoya-protocol/signatories)). | Record the terms when the contribution is made, with the same list of facts every time. The record list above is adapted from Article 17. |
| Linux, All Contributors, CRediT (ways open-source and research projects credit people) | Linux adds a `Tested-by:` line to code changes that "ensures credit for the testers" ([patch guide](https://www.kernel.org/doc/html/latest/process/submitting-patches.html)). [All Contributors](https://allcontributors.org/docs/en/specification) says not to leave out contributions that seem "small". [CRediT](https://credit.niso.org/), an ANSI/NISO standard for research papers, lists 14 contributor roles, including Data curation and Resources. | Credit testing and review, not just code and data. |
| Rules of large open-source projects | Several limit how many seats one company can hold on their leadership bodies: one-third at [Kubernetes](https://github.com/kubernetes/steering/blob/main/elections.md), one-fourth at [Node.js](https://github.com/nodejs/TSC/blob/main/TSC-Charter.md), two of five at [Python](https://peps.python.org/pep-0013/). [OpenTofu](https://github.com/opentofu/org/blob/main/CHARTER.md) limits one company group to two votes. [CNCF](https://github.com/cncf/foundation/blob/main/charter.md) counts "Related Companies" together. At [Apache](https://www.apache.org/foundation/how-it-works/), roles belong to people and are "not tied to your job or current employer or company". | Cap each organization's share, counting related organizations together. |
| BigScience, a 2021-2022 research collaboration that built the BLOOM language model | Contributors couldn't be paid ([Akiki et al., 2022](https://arxiv.org/abs/2212.04960)), so credit came through an author list grouped by role ([BLOOM paper](https://arxiv.org/abs/2211.05100)). The project was "not able to fully establish" the organization meant to govern its data before training started, and it kept each data source separate "to maintain traceability". | Credit by role. Have the record ready before training starts. |
| MELLODDY, a 2019-2022 EU-funded project | Ten drug companies trained one shared model on data they keep secret. Each company's model updates were combined "in a cryptographic, secure way" ([Oldenhof et al., 2022](https://arxiv.org/abs/2210.08871); [CORDIS](https://cordis.europa.eu/project/id/831472)). | Who takes part can be public while the data stays private (GP-3). |
| Genome sequencing projects (2003 policy) | Labs that produced the data kept "the right and responsibility to publish". Others using the data were "expected to acknowledge the source" ([NHGRI](https://www.genome.gov/10506537/reaffirmation-and-extension-of-nhgri-rapid-data-release-policies)). | Give credit without giving control over how data is used. |
| CMS, a physics experiment at CERN | "One vote per institute", no matter how big. People become authors after one year in CMS and six months of approved work on the experiment ([CMS slides, 2015](https://indico.cern.ch/event/402576/contributions/1844996/attachments/1124393/1604732/CMS-induction-CBpresentation-July2015-JDH.pdf)). | One vote per Member. Credit for behind-the-scenes work. |
| EU data spaces (EU-backed systems for sharing data between organizations) | Tracking how data is used is "subject to data sharing contracts", and there are "no generic specifications yet" for a monitoring service to do it ([DSSC Blueprint v2.0, 2025](https://dataspacessupportcentre.atlassian.net/wiki/spaces/BVE2/pages/1071255571)). | There's no standard to copy. Tapestry has to write its own rules. |

None of these projects ties credit, pay, or votes to a measured "value" of the data. Most credit people for code or papers. The one that handled confidential data, MELLODDY, was a closed group of ten funded companies. Tapestry is open to new members, and each keeps control of its own data and nodes, so it needs its own record.

## Rewarding Big Contributors Without Letting Them Decide Alone

The [README](README.md) asks: "How does Tapestry reward major contributors without letting contribution size become unilateral control?" The answer has four parts (rules GP-4 and GP-5):

1. **More credit, not more control.** A Member that supplies most of the computing or data is named for it in the record, release notes, and papers.
2. **A cap for each organization,** counting related organizations together.
3. **A minimum voice for every Member,** however small its contribution. Having a voice doesn't mean a Member's model update is always accepted; updates still have to pass the quality checks.
4. **Caps that still work when Members are missing.** Say the cap is 34% and four of six Members' updates are rejected in a round. The two left would each count for 50%, well over the cap. The fix is a quorum: a minimum number of accepted updates (or, for a vote, Members voting), counted out of all six declared Members, before a round or vote can go ahead. With a quorum of, say, four accepted updates, that round wouldn't go ahead. Open pull request [#361](https://github.com/The-AI-Alliance/tapestry/pull/361) already proposes this for training rounds.

## Can One Dataset Be More Important Than Another?

It depends on what "important" is used for:

- **For combining model updates:** that's Base Model Training's decision. Tapestry's architecture options document already warns that weighting by amount of data is a capture risk.
- **For credit:** keep it simple. Every accepted dataset gets the same kind of credit, and its size is recorded as information, not as a ranking.

This also relates to one of Tapestry's [open questions](../../architecture/open-questions.md) (D6): whether there's a working way to give credit or royalties for data used to train large models.

**Measuring each dataset's value sounds fairer, but the methods aren't ready:**

- **Leave-one-out tests** (train with and without a dataset and compare) and **Shapley values** (a game-theory formula that averages a dataset's effect over many combinations of datasets) can give "inconsistent data value rankings across different runs", because training itself is partly random ([Wang & Jia, 2022](https://arxiv.org/abs/2205.15466)).
- **Influence functions** (a method name, not the "influence" defined above) estimate a dataset's effect without retraining, but they are "fragile" in deep neural networks ([Basu et al., 2020](https://arxiv.org/abs/2006.14651)). They have been used on very large models (52 billion parameters) only as a research tool ([Grosse et al., 2023](https://arxiv.org/abs/2308.03296)). A newer method, [TRAK](https://arxiv.org/abs/2303.14186), lowers the computing cost of these estimates.
- **In federated learning,** where each site trains on its own data and shares only model updates, participants can manipulate their updates "to inflate their own contribution scores" ([Pejo et al., 2025](https://arxiv.org/abs/2509.19921)).
- **Tracing tools** such as [OLMoTrace](https://arxiv.org/abs/2504.07096) find exact matches between a model's output and its training text. That shows where text came from, not how much it mattered.
- **Every score depends on the test data used to measure it.** Tapestry's architecture options document also warns that weighting on biased tests "systematically downweights contributions from the communities Tapestry exists to serve".

Where contributors do get paid today, the rules are simpler. [Shutterstock](https://intercom.help/shutterstock-contributor/en/articles/10594694-shutterstock-data-licensing-and-the-contributor-fund) pays contributors by how much of their content is in a licensed dataset. For genetic sequence data, the countries in the Convention on Biological Diversity found tracking every use "not practical" and set up a shared fund instead ([decision 15/9](https://www.cbd.int/doc/decisions/cop-15/cop-15-dec-09-en.pdf), paragraphs 5 and 16).

**So:** yes in principle, but not reliably enough to decide credit or influence today. It's worth revisiting once a method gives the same ranking across training runs and test data.

## Acceptance Criteria

The design is ready to try out when it handles these cases:

1. A model update trained on local-only data (data that never leaves its node) earns compute and data credit without naming the dataset.
2. A benchmark that may only be used for testing is credited to its author, and its record points to the dataset record that rules out training use.
3. A Member that supplies most of a round's computing is credited for it, while its merge weight and vote share stay under the cap.
4. When four of six Members' updates are rejected, neither remaining Member's merge weight goes over the cap, for example because the round doesn't go ahead.
5. A Member that leaves keeps its past credit, and nothing new is recorded for it.
6. When a community takes its data back, a new record marks it revoked, and a release's contributors list includes it only if that release still contains anything learned from that data.
7. A contributor left out of a release can raise it, and the dispute process, not the coordinator, decides.
8. An individual with no organization is credited under a name they choose and can switch to withheld later.

## Interfaces With Other Work Groups

What this draft asks of other groups:

- **Data Governance:** add a "contributor" field to the dataset record. Credit points to that record, including its rights and allowed-use fields, for everything else.
- **Base Model Training:** keep merge weights under the cap and record them for each round. The contribution types here are for credit only, not for weighting model updates.
- **Infrastructure & Operations:** build the record-keeping ([INF-10](../infrastructure-operations/infrastructure-requirements.md)), including each round's merge weights.
- **Evaluation & Certification:** add an "author" field to benchmark records, linked to the benchmark's dataset record.
- **Security & Privacy:** this group studies the security threats to accepting model updates (threat models), drafted in open pull request [#359](https://github.com/The-AI-Alliance/tapestry/pull/359). Credit should reuse the records from those checks instead of collecting its own.

## MVP Recommendation

MVP means minimum viable product: the smallest useful first version. First steps:

1. Agree on the contribution types, including whether funding is one.
2. Start a simple contributors record that uses the list above and is filled from existing records.
3. Send the field requests above to Data Governance, Evaluation & Certification, and Infrastructure & Operations.
4. Set the caps and each Member's minimum voice when the voting rules are written.
5. Come back to measuring dataset value once records exist.

## Open Decisions and Proposed Answers

These are the group's decisions. Here's a starting answer for each.

1. **Should funding be a sixth type?** Yes. CRediT already has a "Funding acquisition" role. Funding stays under the same caps, so money can't buy votes, seats, or merge weight.
2. **What caps, what minimum voice, and what counts as "related organizations"?** One vote per Member, as at CMS. No Member, with its related organizations, above one-third of any vote or seat count, the same limit as Kubernetes. "Related" means under common control, as in the CNCF rules. GP-5 requires a cap on merge weight too, but Base Model Training picks that number.
3. **Who keeps the record?** This group writes the rules, and Infrastructure & Operations runs the system. No single Member, and no one who runs the coordinator, can change a record alone.
4. **Who confirms a record?** The contributor confirms their own. The steward confirms data records. For a community with no legal entity, the node's Cultural Review Board confirms it. Tapestry's product plan already requires each node to have this local board and lets it approve the use of community data in training (GR-2 in the [PRD](../../strategic-plan/PRD.md)). Unconfirmed records are shown as unconfirmed, not hidden.
5. **How is computing measured?** In training tokens processed (the chunks of text the model trained on). The signed receipts already record this, and it means the same on any hardware. Hosting and other computing outside training rounds is recorded as what was provided.
6. **What can Members see?** Every record, at its disclosure level, plus each round's merge weights, since nobody can check a cap without seeing the weights. The risk of gaming the weighting, noted in GP-6, still needs review.
7. **Should credit bring anything beyond recognition?** Not at first. BigScience, the genome projects, and CMS all worked on recognition and authorship. Access or revenue sharing can come later, as part of the questions TAP-010 leaves open.
