# Contributing to the Data Product Portal

First off, thank you for considering contributing to the Data Product Portal! It's people like you that make this such a great community. We welcome any and all contributions and are excited to see what you'll bring to the project.

To ensure a welcoming and friendly environment, we have a **[Code of Conduct](CODE_OF_CONDUCT.md)** that all contributors, committers, and users must adhere to. Please take a moment to read it before you get started.

For a great introduction to the project, the best place to start is our **[README](README.md)** file.

## How Can I Contribute?

There are many ways to contribute, from writing code and improving documentation to submitting bug reports and feature requests.

* **🐛 Reporting Bugs:** If you find a bug, please first search our [open issues](https://github.com/conveyordata/data-product-portal/issues) to see if it has already been reported. If not, create a new issue with a clear title and a detailed description of the problem.
* **✨ Suggesting Enhancements:** If you have an idea for a new feature or an improvement to an existing one, please open an issue to start a discussion. This allows us to align on the proposal before you invest your time in development.
* **📝 Documentation:** We always need help improving our documentation. If you find something unclear or missing, feel free to open an issue or submit a pull request with your suggested changes.
* **💻 Code Contributions:** You can help by writing code to fix bugs or implement new features. Please follow the development process outlined below.

***

## Our Development Process

As we grow, we are adopting a development process inspired by The Apache Software Foundation to ensure transparency and collaboration. The core idea is to **discuss before you code**.

1.  **Find or Create an Issue:** All work, small fixes included, should be tracked in a GitHub issue. Browse our [existing issues](https://github.com/conveyordata/data-product-portal/issues) to find something to work on. If you want to work on something new, please create a new issue first.
2.  **Claim an Issue:** Comment on the issue to let others know you are working on it.
3.  **Discuss Your Approach:** For any non-trivial change, it is important to discuss your proposed solution in the issue. This helps ensure that your contribution will be accepted and aligned with the project's direction.

### The flow

Features and bugs start differently and end in the same review. Orange steps need a human.

```mermaid
flowchart TD
    subgraph F["Feature"]
        F1["Go / no-go on the issue"] --> F2["Design, for UI changes"]
        F2 --> F3["Shape the solution<br/>ADR for big changes"]
        F3 --> F4["Implement"]
    end
    subgraph B["Bug or question"]
        B1["Triage"] -->|question| B2["Answer and close"]
        B1 -->|bug| B3["Diagnose"] --> B4["Fix with a regression test"]
    end
    F4 --> R1
    B4 --> R1
    subgraph R["Review"]
        R1["Draft PR linked to the issue<br/>self-review"] --> R2["Copilot reviews on open"]
        R2 --> R3{"Useful comments?"}
        R3 -->|"yes, up to 3 rounds"| R4["Fix and re-request"] --> R3
        R3 -->|"no, or after 3 rounds"| R5["Ready for review<br/>committer reviews"]
        R5 --> R6["Merge, issue closes"]
    end
    classDef human fill:#fde2c8,stroke:#d9822b,color:#000
    class F1,F2,F3,B1,R5 human
```

### Labels

Every issue gets a category, `bug` or `enhancement`. Incoming issues also move through these labels:

| Label             | Meaning                                                                                                     | Set                                                      |
|-------------------|-------------------------------------------------------------------------------------------------------------|----------------------------------------------------------|
| `needs-triage`    | New, nobody has looked at it yet.                                                                           | Automatically by the issue templates. Removed at triage. |
| `needs-info`      | We asked the reporter a question and wait for the answer.                                                   | At triage.                                               |
| `ready-for-agent` | Go. Clear enough that an agent can build it without more questions.                                         | At triage.                                               |
| `ready-for-human` | Go. Needs a person: an open design question, a sensitive area like auth or migrations, or a judgement call. | At triage.                                               |
| `wontfix`         | No-go. Closed with a one-line reason.                                                                       | At triage.                                               |
| `caterpie`        | Found by Caterpie, the weekly bug-finding agent. It keeps five of these open.                               | By Caterpie.                                             |

For UI changes, the design is linked in the issue and signed off before it gets a `ready-for-*` label. If you open an issue for work you start right away, add only the category: deciding to do it is the go. The label history tells us how long issues wait for triage, without anyone tracking it by hand.

### Working with agents

Using an AI agent is optional. If you do, these skills fit the steps above:

| Step                | Skills                                                                                                                                                    |
|---------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| Triage              | `triage`                                                                                                                                                  |
| Shape the solution  | `grill-me`, `wayfinder` for big unclear work (local scratch files, no issues), `adr` when the change needs one, `prototype` to test technical assumptions |
| Break it down       | `to-spec`, `to-tickets`                                                                                                                                   |
| Diagnose a bug      | `diagnosing-bugs`                                                                                                                                         |
| Implement           | `implement`                                                                                                                                               |
| Self-review         | `code-review`                                                                                                                                             |
| Human review        | `pr-description`, `teach`                                                                                                                                 |
| Improve the process | `retro`, across many sessions and PRs                                                                                                                     |

Most come from [mattpocock/skills](https://github.com/mattpocock/skills); `adr` and `pr-description` live in `.claude/skills/`.

For Claude Code, each contributor runs `claude plugin install mattpocock-skills@claude-plugins-official --scope project` once per clone. The committed `.claude/settings.json` enables the plugin, but does not download it. Once installed, it updates itself by default.

For Copilot CLI, follow the [installation steps](https://github.com/mattpocock/skills#installation-30-second-setup), then set `autoUpdate` to `true` on the `mattpocock` entry under `extraKnownMarketplaces` in `~/.copilot/settings.json`. The repository's `.github/copilot/settings.json` enables the plugin, but its repository-level `autoUpdate` setting is ignored.

In VS Code or other agents, follow the [installation steps](https://github.com/mattpocock/skills#installation-30-second-setup). The repo-specific configuration these skills read is in `docs/agents/`.

***

## Proposing Major Architectural Changes

Before starting work on a **large feature or significant architectural change**, it is mandatory to first present a design proposal. This prevents wasted effort and ensures that the core team is aligned with your vision.

The process is as follows:

1.  **Create an Issue:** Open a GitHub issue with a title that clearly describes the proposed change (e.g., "Architecture Proposal: [Your Feature]").
2.  **Describe the Architecture:** In the issue description, provide a detailed write-up of your proposed architecture. This should include:
    * The **motivation** and problem you are solving.
    * A high-level **design overview**.
    * Details on how it affects different parts of the application.
    * Any potential **risks or drawbacks**.
3.  **Review by Committers:** Tag the project's committers in the issue. **The project committers are committed to reviewing these proposals in a timely manner.** Implementation should only begin after the proposed architecture has been discussed and has received approval from at least one project committer.

***

## Pull Request Process

We follow a "Review Then Commit" workflow. All contributions are made via Pull Requests (PRs).

1.  **Fork the Repository:** Create a fork of the `data-product-portal` repository to your own GitHub account.
2.  **Create a Branch:** Create a new branch from `main` for your changes. Please use a descriptive branch name (e.g., `feature/new-auth-module` or `fix/login-bug-123`).
3.  **Develop Locally:** Make your changes, ensuring you follow the project's coding style. Make sure to add or update tests as appropriate.
4.  **Commit Your Changes:** Use a clear, descriptive title and explain in the body why the change is needed, not what changed: the diff already shows that. Reference the issue number in your commit messages (e.g., `feat: Add OAuth2 support (#123)`).
5.  **Run Tests:** Before submitting a PR, ensure that the full test suite passes locally.
6.  **Submit a Pull Request:** Push your branch to your fork and open a draft pull request against the `main` branch of the original repository.
    * In the PR description, link to the issue you are resolving (e.g., "Closes #123").
    * Explain why the change is needed and why you chose this approach. Mention what changed only where the diff doesn't make it clear, such as the effect on users.
    * Copilot reviews the draft when it opens. Address its comments and re-request a review until it has nothing useful left, up to 3 rounds. Then mark the PR ready for review; the committer judges any Copilot comments still open.
7.  **Address Feedback:** A project committer will review your PR. They may ask for changes or provide suggestions. Please address the feedback and push your changes to the same branch.
8.  **Merging:** Once the PR is approved by a committer and all automated checks have passed, it will be merged into the `main` branch.

Congratulations! 🎉 Your contribution is now part of the project. We truly appreciate your effort and dedication.

### Rules for every PR

* **Keep it small.** A few hundred changed lines at most. Split a refactor from the behaviour change it enables, or stack PRs. A workflow labels PRs above 400 changed lines, generated files excluded, with `size:large` as a warning.
* **You own all the code, including what an AI wrote.** Read and understand every line before you ask for a review. The description says why and what is risky.
* **Draft means not ready.** Marking a PR ready for review asks for a review now and starts the review timelines below.
* **Automated reviews come first.** CI and an AI review (Copilot, the `code-review` skill) run before a human looks. They never replace the approval.

### Review depth

Every PR needs an approval. Its label sets how deep the review goes:

| Label          | The reviewer                                                                                                        | Examples                                                                                                                        |
|----------------|---------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------|
| `review:light` | Skims: CI is green, the scope matches the title, nothing surprising. The author fixes small remarks before merging. | Docs, dependency bumps, configuration, routine fixes in known code                                                              |
| `review:full`  | Reviews in full before approving.                                                                                   | Authorization and RBAC, Alembic migrations, the plugin and SDK interfaces, breaking API changes, new dependencies, CI workflows |

The author sets the label. External and agent PRs get `review:full` and Dependabot PRs `review:light` automatically. The reviewer can always turn a light review into a full one. All committers review ADRs.

### Review timelines

In working hours, counted from when the author marks the PR ready for review:

| Situation                                 | Expectation            |
|-------------------------------------------|------------------------|
| The reviewer starts                       | Within half a day      |
| The reviewer finishes a `review:light` PR | Within half a day      |
| The reviewer finishes a `review:full` PR  | Within one working day |
| The author answers review comments        | Within half a day      |

GitHub assigns one committer as reviewer. If they haven't started within half a day, or are out, ping them or ask another committer. A reviewer who wants a second opinion adds a second reviewer. The author merges right after the approval. The reviewer merges external PRs.

Prefix review comments with `nit:` for an optional remark and `blocking:` for one the author must fix before merging.

### External contributions

* **Issue first.** Open an issue for any non-trivial change and agree on the approach before you write code.
* **Always a full review**, whatever the size. The PR gets `review:full` when you open it. A committer responds within one working day, even if the answer is "not now".
* **AI-written code** is welcome if you understand it and can explain every change. We may close large PRs nobody asked for.
* **CI on forks.** The tests run only after a maintainer approves them, and never see repository secrets.

***

## Extending the RBAC System

The RBAC system is designed to be extensible. If you need additional actions or scopes:

1. **Define New Actions**: Add action constants to the `AuthorizationAction` enum in the backend and frontend
2. **Apply Authorization Checks**: Use the `Authorization.enforce()` dependency on relevant API endpoints
3. **Update UI**: Conditionally show/hide UI elements based on user permissions
4. **Test Thoroughly**: Ensure new permissions work correctly across all scopes
