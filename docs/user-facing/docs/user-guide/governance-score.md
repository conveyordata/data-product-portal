---
sidebar_position: 3
title: Governance score
---

# Governance score

The governance score shows how well a Data Product follows a small set of built-in governance checks. It helps you build better Data Products, and gives consumers more confidence in the ones they use.

## Why a governance score

In a [data mesh](https://martinfowler.com/articles/data-monolith-to-mesh.html), each team owns its Data Products, and governance is computational: instead of a central team reviewing every Data Product by hand, the platform checks the rules automatically and shows the result where people work. Data mesh also describes what makes a Data Product usable, such as being discoverable, understandable, trustworthy and interoperable.

The governance score is the portal's built-in start on this. You don't have to choose a framework or set up policies first:

- As a producing team, you see what to improve next, and what to do about it.
- As a consumer, you see at a glance how well a Data Product is documented, exposed and maintained before you request access.

The checks are grouped in areas that follow those qualities, but the score does not claim to measure them completely. More checks will follow.

## Where you see it

- **Data Product page**: the score is shown at the top right. Select it to open the **Governance score** tab.
- **Marketplace**: each card shows the score next to the Domain.
- **Product Studio**: the Data Products table has a **Governance Score** column.

## How the score is calculated

The portal assesses every Data Product once a day. Each check earns a score between 0 and 100, and the Data Product score is the average of all checks that apply. Changes you make show up after the next daily assessment.

| Area             | Check                 | Passes when                                                                                                                                  |
|------------------|-----------------------|----------------------------------------------------------------------------------------------------------------------------------------------|
| Discoverability  | Description           | The Data Product has a non-empty description.                                                                                                |
| Discoverability  | About                 | The about page of the Data Product has content.                                                                                              |
| Interoperability | Published Output Port | The Data Product has at least one active Output Port.                                                                                        |
| Reliability      | Reported quality      | Active Output Ports pass when their latest reported quality status is success. When no quality report is available this counts as a failure. |

Reported quality is the share of active Output Ports that pass, so it can be partly earned. When a Data Product has no active Output Ports, the check does not apply and is left out of the score. The Reuse area has no checks yet.

For example, a Data Product has a description but an empty about page, and three active Output Ports, two of which last reported success:

| Check                 | Score            |
|-----------------------|------------------|
| Description           | 100              |
| About                 | 0                |
| Published Output Port | 100              |
| Reported quality      | 67 (2 of 3 pass) |

Its score is (100 + 0 + 100 + 67) / 4 = 67%. Filling in the about page brings it to 92% after the next assessment. If the same Data Product had no active Output Ports, Reported quality would not apply, Published Output Port would fail, and the score would be (100 + 0 + 0) / 3 = 33%.

## Score history and revisions

A full overview of the score, its checks and what to improve can be found on the Data Product page, on the **Governance score** tab. It also shows how the score changed over time.

When the checks themselves change, the portal starts a new assessment revision, marked v2, v3 and so on in the history. Older assessments keep the result they had under their own revision, so part of a score change around a revision is caused by the new rules rather than by the Data Product.

## Restricted checks

Everyone who can see a Data Product sees its score. If a check depends on a resource you cannot access, such as a restricted Output Port, the check is shown as **Restricted**, without its result or details. The same applies in the score history.

## Turning it off

Operators can hide the governance score everywhere by setting `GOVERNANCE_ENABLED: false` in the frontend configuration, or `governance.enabled: false` in the Helm values. It is shown by default.
