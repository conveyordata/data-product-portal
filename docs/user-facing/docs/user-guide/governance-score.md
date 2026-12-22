---
sidebar_position: 3
title: Governance score
---

# Governance score

The governance score shows how well a Data Product follows a small set of built-in governance checks. It is advisory: it does not change who can see, request or use a Data Product.

## Where you see it

- **Data Product page**: the score is shown at the top right. Select it to open the **Governance score** tab.
- **Marketplace**: each card shows the score next to the Domain.
- **Product Studio**: the Data Products table has a **Governance Score** column.

Scores below 33% are red, from 33% orange and from 66% green.

## How the score is calculated

The portal assesses every Data Product once a day. Each check earns a fraction between 0 and 1, and the score is the average of all checks that apply. Changes you make show up after the next daily assessment.

| Area             | Check                 | Passes when                                                                    |
|------------------|-----------------------|--------------------------------------------------------------------------------|
| Discoverability  | Description           | The Data Product has a non-empty description.                                  |
| Discoverability  | About                 | The About page of the Data Product has content.                                |
| Interoperability | Published Output Port | The Data Product has at least one active Output Port.                          |
| Reliability      | Reported quality      | Active Output Ports pass when their latest reported quality status is success. |

Reported quality is the share of active Output Ports that pass, so it can be partly earned. An Output Port without a quality report does not pass. When a Data Product has no active Output Ports, the check does not apply and is left out of the score. The Reuse area has no checks yet.

## The Governance score tab

The **Governance score** card shows the latest score and when it was assessed on the left, and the score history on the right. The history is a line with a dot for every daily assessment, for the last 6 months, the last 12 months or since the first assessment. Hover a dot to see its date and score.

Below the card, each area lists its checks. A check that is not passing shows what to do next, such as **Edit Data Product** or **Go to Output Ports**, and Reported quality lists the Output Ports that did not pass. Use **Not passing** to show only those checks. At the bottom, the **Assessments** table lists every assessment in the chosen period and what changed since the one before.

When the checks themselves change, the portal starts a new assessment revision. The chart draws a dashed line where a new revision starts, and a warning explains what changed. Older assessments keep the result they had under their own revision, so part of a score change around a revision is caused by the new rules rather than by the Data Product.

## Restricted checks

Everyone who can see a Data Product sees its score. If a check depends on a resource you cannot access, such as a restricted Output Port, the check is shown as **Restricted**, without its result or details. The same applies in the score history.

## Turning it off

Operators can hide the governance score everywhere by setting `GOVERNANCE_ENABLED: false` in the frontend configuration, or `governance.enabled: false` in the Helm values. It is shown by default.
