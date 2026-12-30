---
id: choosing-how-to-consume
title: Choosing How to Consume
sidebar_position: 7
---

# Choosing How to Consume

Every request for an [Output Port](./output-ports) is made for someone who will hold the access.
Use a [Data Product](./data-products) when you publish something others use, an [Exploration](./explorations) when you need tools to work on the data without sharing the result, and your own identity when you only want to use something that is already built.

Whichever you pick, the request carries a business justification.
The owner of the Output Port sees who reads their data and why, and can revoke the access at any time.

| You want to                                                                                 | Consume as   | Example                                            |
|---------------------------------------------------------------------------------------------|--------------|----------------------------------------------------|
| Build something that others use                                                             | Data Product | A sales forecast table that the finance team reads |
| Query, join or transform data yourself or with a few colleagues, without sharing the result | Exploration  | Trying out a churn model in a notebook             |
| Read the end result, without building on it or passing it on                                | Identity     | Opening the regional sales dashboard               |

## Data Product: You Publish Something

Consume through a Data Product when your work produces something that other teams or people use: a table, a schema, a dashboard, an app or an AI agent.
The Data Product's [Input Ports](./input-ports) read the data it needs, and its Output Ports publish what it builds.
The Data Product's owner answers for what it reads and for what it publishes.

This also applies when a team builds a dashboard on another team's data.
The team creates a Data Product for the dashboard, and the dashboard becomes one of its Output Ports.
An integration that moves data to another system, or an app that reads with a service account, consumes through a Data Product too, so that it has an owner and a purpose.

## Exploration: You Need to Transform Data Without Sharing the Result

Use an Exploration when you need the platform's tools and infrastructure to query, join, transform or model data, but you don't plan to share the result with other Data Products or other people yet.
It is a personal sandbox, or a shared one for a few direct colleagues.
The people in the Exploration read the data under the business justification of its Input Ports.

An Exploration has no Output Ports, so nothing it reads gets published from it.
This is where you query and transform tables and schemas yourself.
Explorations can't consume Invite only Output Ports.

When the work turns into something others will use, create a Data Product for it and request the Output Ports it needs.

## Identity: You Read the End Result

Request an Output Port for yourself when you want to read or use something that is already built, such as a dashboard, an app or an AI agent: choose **I want access for myself or others** in the cart.
Under **Who needs access?** you can pick someone else or a Group instead of yourself.
The Output Port's owner can also grant access to a user or a Group directly.
Identity access is the end of the chain: you take the information out of it, but you don't build anything new on it or share the data further.
If you do, consume through an Exploration or a Data Product.
The Output Port's [Access Type](./output-ports#access-management) decides whether the owner approves your request. If you can approve requests for the Output Port yourself, the ones you make are approved immediately, also for others. You can't request an Invite only Output Port: only its owner can grant access.
A Group gets access as a Group: who belongs to it is managed in your identity provider, not in Portal.

The Technical Assets in an Output Port decide whether identities can request it.
A dashboard is usually open to identities, and a table usually only to Data Products and Explorations.
To query or transform tables yourself, use an Exploration.
