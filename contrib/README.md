# Contributed Ideas & Techniques (`contrib/`)

This directory is a staging area for **contributed ideas, techniques, and experiments** offered to Project Tapestry for consideration. It is intentionally lightweight: a place to share work-in-progress proposals and prototypes (i.e., at various levels of maturity), notes, datasets-pointers, and references without first having to fit them into the main package or `docs/` taxonomy.

Think of `contrib/` as the front porch. Promising contributions may later be promoted into `src/`, `docs/`, or `examples/` after discussion and review. Material here is **not** part of the supported codebase and carries no stability guarantees.

## Current Contributions

| Contribution | Contributor(s) | Status | What it is |
| :----------- | :------------- | :----- | :--------- |
| [`14H034160212-conflict-aware-fusion`](14H034160212-conflict-aware-fusion/README.md) | [@14H034160212](https://github.com/14H034160212) | Candidate | LIRE + RLVF post-training stages that teach a base model to halt on logically inconsistent premises instead of deducing through them |
| [`14H034160212-logically-grounded-dpo`](14H034160212-logically-grounded-dpo/README.md) | [@14H034160212](https://github.com/14H034160212) | Candidate | Verifier-based DPO/PPO preference pipeline replacing reference-text similarity with an NLI-entailment reward for checkable explanations |
| [`build4me2-contribution-validator`](build4me2-contribution-validator/README.md) | [@build4me2](https://github.com/build4me2) | Candidate | Admission-safety validator that checks a consortium contribution for parameter coverage, shape/dtype compatibility, finite values, and update magnitude before the outer merge |
| [`jmeyer7222-rulecard-privacy-check`](jmeyer7222-rulecard-privacy-check/README.md) | [@jmeyer7222](https://github.com/jmeyer7222) | Speculative | Small-site re-identification check for federated rule cards (#324): small cohorts, differencing between rules, before a card is shared |
| [`jneums-consortium-experiment`](jneums-consortium-experiment/README.md) | [@jneums](https://github.com/jneums) | Speculative | Deterministic measurement layer around the consortium-training proof of concept |
| [`jneums-cultural-cpt-validation`](jneums-cultural-cpt-validation/README.md) | [@jneums](https://github.com/jneums) | Speculative | Runnable harness for EXP-001: does culturally grounded continued pretraining shift alignment beyond language exposure? |
| [`jneums-flower-wan-spike`](jneums-flower-wan-spike/README.md) | [@jneums](https://github.com/jneums) | Speculative | De-risk spike for #70: 2B-parameter weight round-trip through a Flower SuperLink over a real WAN |
| [`luzanikita-formal-spec`](luzanikita-formal-spec/README.md) | [@luzanikita](https://github.com/luzanikita) | Speculative | Using a formal specification system, [Quint](https://quint.sh) to carefully specify and verify systems. |
| [`nguyennm1024-sociocultural-alignment`](nguyennm1024-sociocultural-alignment/README.md) | [@nguyennm1024](https://github.com/nguyennm1024) | Speculative | LoRA + consortium learning + Inglehart–Welzel evaluation for sovereign cultural alignment (Vietnamese case study) |
| [`oli-sovereign-eval-evidence`](oli-sovereign-eval-evidence/README.md) | [@welttowelt](https://github.com/welttowelt) | Speculative | Evidence layer connecting cultural-alignment evaluation, data sovereignty, and certification claims |
| [`revenue7-eng-attested-contribution`](revenue7-eng-attested-contribution/README.md) | [@revenue7-eng](https://github.com/revenue7-eng) | Speculative | Verifies a TPM 2.0 quote that ties a contribution manifest to an enrolled node in an approved measured state |

Statuses are `Speculative`, `Candidate`, or `Promoted` — see
[State the Readiness Level](#state-the-readiness-level) and
[Promotion to Production](#promotion-to-production) below. The table is
maintained by hand for now: when you add a contribution, add your row.

## How to Contribute

We follow normal _GitOps_ practices (see the top-level [`CONTRIBUTING.md`](../CONTRIBUTING.md)). To add a contribution:

1. **Fork and branch** the repository.
2. **Create your own subdirectory** under `contrib/`, named with your handle/org and a short topic, e.g.:
   - `contrib/jane-doe-cultural-eval/`
   - `contrib/acme-labs-federated-tuning/`
3. **Add your contents** to that subdirectory. The details are described in the next section. At minimum include:
   - A short `README.md` describing the idea, motivation, status, and how to use or evaluate it.
       - You are encouraged to link to other documentation in the repo, such as under the [`docs`](../docs) directory. When you do so, follow the _Tips_ in [Working with the Technical Documentation](../README.md#working-with-the-technical-documentation) in the repo's top-level [`README.md`](../README.md).
   - A `LICENSE` (or `LICENSE` reference) covering the contents — see [Licensing](#licensing) below.
4. **Check the reviewer checklist** below before opening the pull request.
5. **Open a Pull Request.** Keep each PR focused on a single contribution. Use the PR description to explain what you're proposing and what feedback you're looking for.
6. **Sign your commits** with DCO (`git commit -s ...`). See the [DCO section](../CONTRIBUTING.md#developer-certificate-of-origin-dco) for details.

A maintainer will review, discuss, and either request changes, merge for further consideration, or suggest a better home for the work. Merging into `contrib/` signals "accepted for consideration," not endorsement or production-readiness.

### Suggested Subdirectory Layout

The details about each file are discussed below.

```
contrib/
└── <your-handle>-<topic>/
    ├── README.md      # What it is, why, status, how to try it
    ├── LICENSE        # License for this contribution (optional)
    ├── .custom.mk     # Customize project-wide make targets, like "tests" (optional)
    ├── .targets.mk    # Add project-wide make targets for the contribution (optional)
    ├── Makefile       # Standalone make processes; not connected to the main make processes (optional)
    ├── src/...        # code and tests
    └── docs/...       # Other notes, diagrams, data pointers, etc.
```

## The Project-wide Make Processes

The files `.custom.mk` and `.targets.mk` are optional files that tie your contribution into the project-wide `make` processes. (Note the leading `.` in the names) They are _include_ files that will be read by the top-level `Makefile` and `.common.mk` files.

There are two files because they play two different roles and they are loaded in two different ways. We discuss the details below, but briefly, here is how they are used and what you need to know:

* `.custom.mk` - Used to override the behaviors of common targets like `tests`, `format`, etc.
* `.targets.mk` - Used to define targets for the contribution that will be visible in the top-level `make` process, such as commands to run the contribution's code examples.

You can find examples of these files in some of the `contrib/*` directories. In particular, see `contrib/jneums-cultural-cpt-validation` for a full example.

Optionally, you can include your own `Makefile` for other "standalone" purposes that don't need exposure in the top-level processes. If useful, your `Makefile` can include `.common.mk` using a relative path to it:

```makefile
include ../../.common.mk
```

Next, we will discuss the quality enforcement `make` targets and how to customize them using `.custom.mk`. Then, we will discuss defining custom targets for running your examples, if any.

### Understanding the Code Quality Enforcement Process

The top-level `Makefile` has a target `before-pr`, which we ask everyone to run before opening a pull request.

```shell
make before-pr
```

This target builds the following targets used to format the code and verify that **all** existing _production_ code under `src` meets our quality criteria:

| Targets | Purpose |
| :------ | :------ |
| `format` | Format the Python code consistently. |
| `ruff` and `pylint` | _Lint_ the code for potential problems. |
| `type-check` | Verify the optional type annotations are valid. |
| `tests` | Run the unit tests. |

All these targets are defined in the top-level `.common.mk` file.

> [!WARNING]
> The `format` target may modify your source code. Inspect those changes and commit them. If you think they are "wrong" in some way and the formatting should be changed globally for all source code, [post an issue](https://github.com/The-AI-Alliance/tapestry/issues). If you just want to disable the reformatting for your contribution, use the mechanisms described below.

> [!NOTE]
> There is a recently-added target `run-executables`, which is discussed in the next section on custom targets, that will be added to `before-pr` quality check when we decide it is stable enough for regular use.

**_By default, these same quality targets are built for every contribution, too!_** However, since `contrib` contributions are not necessarily production quality, and we want to encourage such contributions with minimal "friction", we provide a _protocol_ to customize which quality checks are skipped. This is how `.custom.mk` is used.

> [!TIP]
> If you intend for your contribution to become part of the production code, it will eventually be necessary for all these quality enforcement targets to work successfully for your contribution, so we recommend making them work ASAP.

Before discussing customization options, let's describe how you can build these quality `make` targets for your contribution, without running them for all code.

First, to run the checks for _all_ the contributions, start in the _top-level directory_ and run either of the following commands:

```shell
make before-pr-contrib   # Run all of the checks for all contrib/*
make contrib-type-check  # Run just `type-check` for all contrib/*
```

(Substitute `type-check` with any of the other quality check targets mentioned above, as desired.)

To run checks for your contribution only, let's assume it is named `contrib/johndoe-foo`, then use the following commands **in the top-level directory** to run all the `before-pr` quality targets or just the `type-check` check (for example):

```shell
make CONTRIB_DIRS=contrib/johndoe-foo before-pr-contrib
make CONTRIB_DIRS=contrib/johndoe-foo contrib-type-check
```

> [!TIP]
>
> 1. You can define `CONTRIB_DIRS` with multiple, space-separated directories; just be sure to quote the definition!
> 2. Problems found while type checking often take the most time to fix, use this command instead to continuously and automatically re-run the type checker as you fix issues and save the files:
> ```shell
> make CONTRIB_DIRS=contrib/johndoe-foo contrib-type-check-watch
> ```
> Exit using control-C.
> The `-watch` suffix works for most targets!

### How to Customize the Quality Checks

You can find examples in most of the `contrib/*` directories. Customization is done by creating a `.custom.mk` file in your directory. Here is an example, `contrib/jneums-consortium-experiment/.custom.mk` (at the time of this writing):

```makefile
override define help_targets_message
${HIGHLIGHT}Help for the consortium-training prototype targets:${_END_BOLD}${_END}

${CODE}make consortium-experiment-all${_END} # Make all the following targets.
${CODE}make consortium-experiment${_END}     # Run deterministic PoC metrics for consortium-training rounds.
${CODE}make consortium-tests${_END}          # Run only the consortium-training prototype tests.
endef

# This definition effectively skips the "pylint" and "type-check" targets defined
# in the top-level Makefile.
pylint-command type-check-command:
  @echo "${skip-command-target-message}"
  @true
```

Two of the supported customization mechanisms are shown here. Before we explain them, let's explain the use of strings like `${HIGHLIGHT}...${_END_BOLD}${_END}` and `${CODE}...${_END}` in the `help_targets_message`. These `make` variables provide color highlighting of the output, which you can omit if you want, but they are designed to provide more _pleasing_ output.

`${CODE}` starts a color change for the text that follows and `${_END}` stops it, reverting to the normal console colors. For `${CODE}`, a light green foreground color is used, intended for showing "code" examples, like CLI commands.

`${HIGHLIGHT}` uses blue as the text _background_ color and the console's default background color is used for the text's _foreground_ color. When the colors are reversed like this, we refer to the _scheme_ as "bold"; `${_END_BOLD}` switches the colors, while `${_END}` resets everything back to the default console colors.

> [!TIP]
> Try these commands to see the colors in action:
> ```
> make help
> make show-colors
> ```

See `../.console-colors.mk` for more details about these and other highlighting definitions. See other message definitions in `../.common.mk` for more examples, as well as the examples below that use `${INFO}`, which behaves similarly to `${CODE}` (it takes affect until `${_END}` is seen) and `${INFO_LABEL}`, which shows a highlighted leading "label", `INFO:`, and immediately resets to the normal output, so `${_END}` isn't necessary.

#### Help on Custom Targets You Define

Now back to the two customization features mentioned above.

In a moment, we will show how you can define custom `make` targets that can be  demonstrate your contribution (defined in a separate `.targets.mk` file). In `.custom.mk`, the definition you provide for `help_targets_message` is a brief description of all these commands. Note the use of the `override` keyword in the definition, which is required.

This message will be printed whenever the user runs `make help-targets` in the repository root directory, along with similar messages for all the other contributions. In this example, there are three program targets defined, `consortium-experiment-all`, `consortium-experiment`, and `consortium-tests`.

> [!NOTE]
> Note the `override` keyword for the definition for `help_targets_message`. By default, the top-level `.common.mk` provides a default definition, but we _override_ it here to customize it for this particular directory.

Try `make help-targets` in the top-level directory to see all the help messages about targets in contributions, as well as the main code base.

#### Disable Some Quality Checks

The second customization mechanism is shown above in `.custom.mk` for _disabling_ two quality checks, `pylint` and `type-check`. These quality targets don't currently pass (in that example), nor do they need to pass for this proof of concept. Hence, they are disabled by _overriding_ the definitions of the `pylint-command` and `type-check-command` targets to print a warning message (as a reminder to the user), but not actually invoke `pylint` and `type-check`, respectively.

How are these targets used? In the top level `.common.mk`, the `pylint` target is defined as follows (the other quality targets like `type-check` are similar):

```makefile
pylint:: pylint-prerequisite pylint-command pylint-postrequisite
pylint-prerequisite pylint-postrequisite::
pylint-command::
  @echo "${INFO} $@: Running 'pylint' on the code in ${SRC_DIR}.${_END} (configuration in pylintrc.toml)"
  uv run pylint ${SRC_DIR}
```

The `pylint-prerequisite` and `pylint-postrequisite` are placeholders, discussed below.

> Actually, this is _conceptually_ what happens; the implementation is a little more sophisticated to suppress some warnings from `make` about overriding targets like `pylint-command`. If you are interested in the details, read the long comments in `.common.mk` that explain how this implemented.

If you don't override the definition of `pylint-command` in your `.custom.mk`, the definition in `.common.mk` will be used to run `pylint` on your code.

> [!NOTE]
> Anytime you disable a quality check by overriding the definition of `*-command`, please use the _recipe_ shown in the example above, so the warning message is issued as a reminder, for the user's benefit!

> [!TIP]
> Run the command `make contrib-pylint` to see which contributions disable `pylint` and the reminder message printed for them.

The third and fourth customization mechanisms are "suggested" in the snippet from the top level `.common.mk` above. The `pylint-prerequisite` target does nothing by default, but if you need to do something _before_ `pylint` is invoked, you can add a definition for this target in your `.custom.mk` file. Similarly, `pylint-postrequisite` does nothing by default, but it can be defined to do work after `pylint` finishes, for example, cleaning up temporary files.

Let's look at an example prerequisite. Suppose your contribution has unit tests, but it needs its own `.venv` Python environment, because of dependencies that aren't needed by the project at a whole. The following example uses a prerequisite hook that runs before the tests to set up the custom environment for your contribution _only_. We assume your dependencies are listed in a `requirements.txt` file:

```makefile
unit-tests-prerequisite::
  @cd ${SRC_DIR}; \
    if [ -d .venv ]; \
    then echo "${INFO_LABEL}'.venv' already exists; not running 'uv venv'."; \
    else \
      uv venv; \
      echo "${INFO_LABEL}running: uv pip install --requirements requirements.txt"; \
      uv pip install --requirements requirements.txt; \
    fi
```

Recall from above that `SRC_DIR` will be defined to be `contrib/<you>-<your-contribution>` in a recursive invocation of `make`. The `${INFO_LABEL}` renders a bright green `INFO:` prefix, so the messages stand out. Of course, such messages are optional, as are the uses of `${INFO_LABEL}`, etc.

### How to Add Custom Targets

The fourth customization mechanism uses a separate optional file, `.targets.mk`, in your contribution directory, where you can define custom targets that will be visible to the top-level `make` process. For example, you should consider adding targets to run demonstrations of your contribution. _Also add help messages for them, as mentioned above, in `.custom.mk`._

Here is an example adapted from `contrib/jneums-cultural-cpt-validation/.targets.mk`:

```makefile
CULTURAL_CPT_DIR := contrib/jneums-cultural-cpt-validation

.PHONY: cultural-cpt-all cultural-cpt-validation cultural-cpt-aggregation cultural-cpt-stats cultural-cpt-tests cultural-cpt-fetch-seed cultural-cpt-validate-corpus

executables:: cultural-cpt-all
cultural-cpt-all:: cultural-cpt-validation cultural-cpt-aggregation cultural-cpt-stats cultural-cpt-tests cultural-cpt-fetch-seed cultural-cpt-validate-corpus

cultural-cpt-validation::
  @echo "${INFO} Running the EXP-001 cultural-CPT validation (smoke mode)... ${_END}"
  PYTHONPATH="${PWD}/src:${PWD}/${CULTURAL_CPT_DIR}" \
    uv run python ${CULTURAL_CPT_DIR}/run.py

...
```

There are several things to note in order to define `.targets.mk` correctly.

1. `targets.mk` is loaded _globally_ by the repository's top-level `Makefile` (actually. `common.mk` does this). Hence, _all names have to be unique across the project_, including variable and target names. This loading happens in the context of the repository root directory, because the targets are meant to be invoked in the root directory.
1. Because all the `.targets.mk` files are included in the top level `Makefile`, your `.targets.mk` file doesn't need to include the top level `.common.mk`. The definitions in `.common.mk` will be visible to it.
1. The optional, convenience variable defined here, `CULTURAL_CPT_DIR`, is defined relative to the repository's root directory.
1. Don't define targets for running your unit tests. They will be picked up automatically by the global `make unit-tests` command.
1. The `executables` target is a global target already declared as `.PHONY`. Note that it just uses the `cultural-cpt-all` as a dependency to run all the targets. More details below.

To be sure your target names are unique, run `make help-targets` in the top-level directory and verify that no other contributions have targets with the names you want to use. This is necessary since all of them are visible at the top-level `make` invocation.

Once you have added one or more custom targets to a `.targets.mk`, verify they work by going to the repository root directory and running `make my_target`, such as `make cultural-cpt-all` in the example. Or, if the target takes a long time to run, try `make -n my_target` and verify that the correct commands that _would be run_ are printed out.

#### About the `executables` Target

The definition shown above `executables:: cultural-cpt-all` (note the double colon, `::`) _adds_ `cultural-cpt-all` as a dependency for the global target, `executables`. This target supports the ability for users to run _all_ the example programs in `contrib` and the main `src` tree with one `make` command, `make run-executables`. Once we decide this is stable enough for use in automation, we will add this target to `before-pr`.

In the example above, we simple add all the `cultural-cpt-*` targets to this global list. However, this assumes that all of them can run without special setup, as part of automation. If you have example targets that require special setup, for example, configuring an inference service, then don't include them as dependencies for `executables`. (Eventually, we will try to support such examples more seamlessly.)

## Reviewer-Friendly Checklist

Contributions are much easier to review, discuss, and eventually adopt when
they are small, runnable, and explicit about their maturity. It is preferable to submit many small PRs for a single contribution.

### Keep the Review Manageable

- Prefer several focused submissions over one large PR that mixes ideas,
  experiments, data notes, and implementation changes.
- Make the `README.md` a "travel guide" through the contribution: what
  to read first, what to run, where the important code or data pointers live,
  and what result a reviewer should expect.
- Keep code and documentation readable enough that another contributor can
  continue the work without reverse-engineering your intent.

### Explain How to Run It

Tell reviewers how to run the contribution from beginning to end:

- Required hardware, accelerators, cloud resources, credentials, datasets, or
  model downloads.
- Setup commands, environment variables, and expected working directory.
- The exact command sequence for the main demo, experiment, or analysis.
- Expected runtime, approximate resource use, and expected outputs.
- Known limitations, shortcuts, skipped steps, or non-deterministic results.

Whenever possible, automate any workflow and command with definitions in `.targets.mk`, a custom `Makefile`, and/or shell scripts, so the reviewer does not have to reconstruct the command sequence manually.

### State the Readiness Level

Be clear about the kind of contribution you are making:

- **Speculative / exploratory:** a proof of concept, research sketch,
  comparison, or early experiment. These can be lightweight, but they should
  still be runnable or clearly marked as design-only.
- **Candidate for adoption:** code that could move into the production
  `src/` or `examples/`, or documentation that could move to `docs`.
  Try to minimize the follow-up work required. Code will need good test coverage
  type checking, etc.

For code that might be adopted later, reduce integration friction:

- Follow the repository's `uv` and `make` conventions.
- Match the package/test shape used under `src/` so the contribution can be
  moved later without many small rewrites.
- Use `argparse` or an equivalent CLI framework for command-line tools, with
  helpful descriptions for every argument.
- Include automated tests for behavior that Tapestry would rely on.
- Use type annotations for (almost) everything and make sure the `type-check` target passes, as well as the other quality checks discussed above.

## Promotion to Production

The exact promotion process is **TBD**, but the skeleton is what you would
expect:

- **Who decides:** the maintainers, after discussion on an issue or the
  contribution's PR.
- **What must be true:** the "candidate for adoption" criteria above — the
  full quality gates pass without skips (`format`, `lint`, `type-check`,
  `tests`), the package/test shape matches `src/`, and the contribution has
  demonstrated value worth supporting.
- **How it happens:** a normal PR that moves the code under `src/` (or the
  material under `docs/` / `examples/`), with its tests, and updates the
  contribution's status to `Promoted` in the index above.

## Contribution Policy

Keep it simple, but please respect the following:

### Scope & Neutrality

`contrib/` is a staging area for ideas that advance Project Tapestry — not a place to advertise products or steer the project toward a single vendor or ecosystem. Even a "merged for consideration" contribution lives permanently under the AI Alliance's name, so we keep this space vendor-neutral. This mirrors the [Kubernetes Documentation Content Guide](https://kubernetes.io/docs/contribute/style/content-guide/): _"feature docs aren't a place for vendors to advertise their products."_

- **On-mission.** Contributions should be relevant to Tapestry's work (sovereign/consortium training, data governance, evaluation, supporting infrastructure). Adjacent work from other domains is welcome when it's reframed around what it teaches Tapestry — but a contribution whose _primary purpose_ is to promote an external project, product, token, or ecosystem doesn't belong here.
- **Cite, don't promote.** Reference external tools, datasets, standards, or prior work — including your own — when they're genuinely relevant (e.g. evaluation harnesses, public benchmarks, published standards). Attribute them clearly and link to a canonical source. The line isn't whether something is named; it's whether the naming is the point: no marketing language, no calls to action, and no links to commercial, rewards, airdrop, or token pages.
- **Keep it proportionate.** Examples should illustrate a principle, not serve as a portfolio. Self-references are fine as honest provenance — just keep them brief and in service of the idea, and drop a brand name entirely if the point stands without it.

If you're unsure whether something fits, open a [Discussion](https://github.com/The-AI-Alliance/tapestry/discussions) before submitting a PR.

### Licensing

Every contribution must be clearly licensed. Unless you state otherwise, Tapestry's default licenses apply:

| Content type | Default license |
| :----------- | :-------------- |
| Code | [Apache 2.0](../LICENSES/LICENSE.Apache-2.0) |
| Documentation | [CC BY 4.0](../LICENSES/LICENSE.CC-BY-4.0) |
| Data | [CDLA Permissive 2.0](../LICENSES/LICENSE.CDLA-2.0) |

If your contribution uses a different (but compatible, permissive) license, state it explicitly in your subdirectory's `LICENSE` and `README.md`. Contributions without a clear, _compatible_ license cannot be accepted.

### Copyright and Data Clearance

By opening a PR you affirm (via DCO) that:

- The contribution is **yours to give**, or you have the rights/permission to contribute it.
- It does **not** include copyrighted text, code, model weights, or data that you are not licensed to redistribute.
- Any included or referenced **datasets are cleared** for the intended use — no scraped/restricted/PII-laden data without appropriate rights and handling. When in doubt, contribute a *pointer and description* rather than the raw data, and flag any handling constraints.
- It does not violate third-party terms of service, NDAs, or export-control restrictions.

### Security

- **Do not commit secrets** — no API keys, credentials, tokens, or private endpoints.
- Don't include malicious, obfuscated, or unsafe-to-run code. Note any external dependencies or commands a reviewer would execute.
- Flag anything that touches authentication, networking, or executes untrusted input so reviewers can take a closer look.

### Conduct

All activity here follows the [AI Alliance Code of Conduct](https://github.com/The-AI-Alliance/community/blob/main/CODE_OF_CONDUCT.md) and the policies in [`../CONTRIBUTING.md`](../CONTRIBUTING.md).

## Questions / Contacts

Not sure if something fits? Do you want to discuss an idea before opening a PR? Please start a [GitHub Discussion](https://github.com/The-AI-Alliance/tapestry/discussions).
