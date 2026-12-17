---
sidebar_position: 6
title: Asking the assistant
---

# Asking the assistant

Click the witch or wizard at the bottom of the sidebar to ask a question about the portal. The assistant can:

- Explain how the portal works, based on this documentation
- Look up what exists in your portal, such as Data Products, Output Ports and enabled integrations
- Tell you what you have and may do: your roles, requests, pending approvals and permissions
- Link to the page you need

It can't change anything in the portal and it can't read the data itself. It declines questions that are not about the portal.

:::warning
The assistant is experimental. Its answers can be wrong, so check them before you act on them.
:::

## What it can see

The assistant looks things up as you. A Hidden Data Product or an Invite only Output Port that you can't open in the portal is not visible to the assistant either.

## Privacy

Before your first question, the assistant shows which AI model your questions go to and asks you to agree. It asks again when your administrators switch to another model or provider. Without your agreement nothing is sent.

Sent to the AI model:

- Your question and the earlier messages in the same conversation
- The address of the portal page you are on
- What the assistant looks up to answer you. This can include names and email addresses, your roles and requests, and details of everything you can see in the portal.

Don't enter personal or confidential information.

Stored by the portal, for each question: who asked, when, which model answered, how the question ended, how long it took and how much the model was used. Your chats are stored for 30 days after their last question, so you can open them again from the history in the assistant; only you see them in the portal, but administrators with access to the database can read them like any other portal data. When you rate an answer, the portal keeps that question and answer with your rating, the reason and your comment, to improve the assistant; the rating, reason and model are also sent to the portal's product analytics, without the text. With `ASSISTANT_TRACE_CONTENT` turned on, questions and answers also go to the configured tracing backend. What the AI provider keeps depends on your organisation's agreement with that provider.

## Limits

- You can ask 30 questions per hour, unless your administrators chose another number.
- An answer that takes longer than a minute is stopped. Ask a simpler question or try again.

## When it doesn't work

| Message                                            | What to do                                                                                                        |
|----------------------------------------------------|-------------------------------------------------------------------------------------------------------------------|
| The assistant is not set up on this portal         | An administrator has to [connect an AI model](../developer-guide/installation.md#assistant).                      |
| You can ask 30 questions per hour, try again later | Wait until your earlier questions are more than an hour old.                                                      |
| The assistant could not reach its model            | The AI provider is down or refuses the request. Try again later, and tell an administrator if it keeps happening. |

Use **Yes** or **No** under an answer to tell your administrators whether it helped.
