# LEO Bot User Guide

> Audience: PropTech and real-estate business users
>
> Demo role: **CEO / Executive**
>
> Demo environment: `https://leobot.example.com`

This guide explains how to use LEO Bot for real-estate portfolio management,
project sales, customer relations, investment opportunities, KPIs, knowledge,
executive decisions and public knowledge chat.

Screenshots are viewport captures taken with Playwright. They show the most
important area of each screen and are not full-page screenshots.

## How to read this guide

Each feature in this guide is organized around three decisions:

| Question | Purpose |
|---|---|
| **What** is this screen or capability? | Understand the business object, source data and available controls. |
| **Why** is it useful? | Understand the operational, commercial or governance outcome. |
| **How** do I use it safely? | Follow the verified workflow, responsible role and evidence requirements. |

LEO Bot is a decision-support platform, not an authoritative substitute for
approved contracts, legal advice, valuation opinions, accounting records or
executive approval. Every user should distinguish:

* **System data** — values produced or maintained in governed records;
* **AI summary** — a generated explanation that must be checked against evidence;
* **Decision** — an accountable action by a person with the required role.

Use the guide as follows:

1. Start with **What** to identify the correct module.
2. Use **Why** to understand its operational value and control purpose.
3. Follow **How** to execute the workflow and leave an auditable result.

## Role and scope model

| Role | Primary use |
|---|---|
| CEO / Executive | Strategic overview, reports, investment review and management actions |
| Business Director | Portfolio, projects, inventory, sales performance and team follow-up |
| Sales | Lead/customer work, unit availability and sales pipeline |
| Finance / Accounting | KPIs, cash flow, receivables, costs and financial verification |
| Legal / Compliance | Legal entities, obligations, evidence and approval controls |
| Knowledge Manager / Reviewer | Source approval, ingestion, evidence and public publishing |
| Administrator | Identity, role permissions, user status, audit and system operations |

Menu visibility and action availability follow the role and tenant scope. A
screen may be visible but an action can remain disabled or hidden.

## Feature map: What / Why / How

| Feature | What it provides | Why it matters | How to use it |
|---|---|---|---|
| LEO AI Chatbot | Evidence-grounded answers from approved knowledge and records | Reduces search time and keeps answers inside the tenant boundary | Select sources, ask a specific question and verify evidence |
| Dashboard | Executive metrics and portfolio health | Provides a fast, role-based operational overview | Read totals, open a module and verify the live summary |
| Executive Overview | Brief, risks, decisions and management actions | Turns information into owned, dated actions | Review, create, assign, block, resolve or cancel actions |
| Investment Pipeline | Opportunity stages, verification and financial scenarios | Supports investment due diligence and scenario comparison | Open an opportunity, compare Base/Downside/Upside and review reports |
| Project & Sales Performance | Inventory, sales funnel and project KPIs | Improves sell-through and operating follow-up | Select a project, inspect unit status and open the recommended action |
| Projects & Unit Inventory | Project and individual-unit records | Keeps portfolio and sales records consistent | Search, open, create or update records within the approved scope |
| Customer Profile | Persona, lead, transaction and activity context | Supports customer and sales follow-up | Search, filter and open the appropriate profile |
| Surveys | Structured response and feedback collection | Gives measured evidence for projects and services | Check version, publish, collect responses and review results |
| Business KPIs | Actual, target, variance and quality status | Connects evidence to business outcomes | Select KPI, verify source/timestamp and review actions |
| Knowledge Sources | Governed upload, approval, chunking and retrieval | Establishes the evidence boundary for AI answers | Upload, review, approve, process and test the source |
| Public Knowledge Chat | Approved public document chat | Gives users a focused 5W1H knowledge experience | Share the public URL and ask only within the document scope |

## Contents

1. [Sign in](#1-sign-in)
2. [Sidebar navigation](#2-sidebar-navigation)
3. [LEO AI Chatbot](#3-leo-ai-chatbot)
4. [Dashboard](#4-dashboard)
5. [Executive Overview](#5-executive-overview)
6. [Investment Pipeline](#6-investment-pipeline)
7. [Project & Sales Performance](#7-project--sales-performance)
8. [Projects & Inventory](#8-projects--inventory)
9. [Unit Inventory](#9-unit-inventory)
10. [Land & Investment Deals](#10-land--investment-deals)
11. [Customer Profile](#11-customer-profile)
12. [Surveys](#12-surveys)
13. [Business KPIs](#13-business-kpis)
14. [Legal Entities](#14-legal-entities)
15. [Knowledge Sources](#15-knowledge-sources)
16. [Processing & Indexing Jobs](#16-processing--indexing-jobs)
17. [Activity & Audit](#17-activity--audit)
18. [Role Permissions](#18-role-permissions)
19. [User Management](#19-user-management)
20. [Public Knowledge Chat](#20-public-knowledge-chat)
21. [Management actions](#21-management-actions)
22. [Daily CEO workflow](#22-daily-ceo-workflow)
23. [Troubleshooting](#23-troubleshooting)

---

## 1. Sign in

Open:

```text
https://leobot.example.com/admin
```

Enter your username and password, then select **Sign in**.

Demo account:

```text
Username: ceo
Password: Leo@2026
```

![Dashboard sign-in screen](./images-en/01-login.png)

After sign-in, the top-right area shows the current organization, role and
online status.

### 1.1. Switch role

If a user has multiple executive roles, open the role/account menu and select
the desired role.

Changing role can change:

- visible sidebar items;
- available records;
- edit or manage buttons;
- approval and audit capabilities.

### 1.2. Change language

Use the language selector in the top bar to switch between English and
Vietnamese. The preference is saved in the browser.

---

## 2. Sidebar navigation

The sidebar is organized for the real-estate business workflow.

### PLATFORM

- LEO AI Chatbot

### EXECUTIVE WORKSPACE

- Dashboard
- Executive Overview
- Investment Pipeline
- Project & Sales Performance

### PORTFOLIO & SALES

- Projects & Inventory
- Unit Inventory
- Land & Investment Deals
- Customer Relations
- Customer Profile
- Surveys

### INSIGHTS & OPERATIONS

- Business KPIs
- Legal Entities
- Knowledge Sources
- Processing & Indexing Jobs

### ADMINISTRATION

- Activity & Audit
- Role Permissions
- User Management

Menu items are hidden when the current role cannot view or manage that module.
On desktop, use the collapse control in the sidebar to switch to icon-only mode.

---

## 3. LEO AI Chatbot

Open **LEO AI Chatbot**.

![LEO AI Chatbot screen](./images-en/02-leo-ai-chatbot.png)

The chat screen contains:

- an enterprise assistant status;
- conversation history;
- Knowledge Sources;
- Executive Questions;
- a source search field;
- the message composer;
- answer evidence references.

### 3.1. Ask a question

Type a question in the composer and press Enter or select the send button.

Examples:

- “Summarize inventory and overdue receivables for ENTERPRISE River Park.”
- “Which projects have a low sell-through rate?”
- “Which investment opportunities are ready for review?”
- “Which legal obligations are due in the next 14 days?”
- “Which actions should improve project sales performance?”

### 3.2. Select knowledge sources

Use the Knowledge Sources control to limit the answer scope.

Available source groups include:

- All sources;
- Projects;
- Units;
- Land and investments;
- Business KPIs;
- Other configured sources.

Selecting a smaller, relevant scope generally produces a more focused answer.

### 3.3. Use Executive Questions

The Executive Questions panel provides ready-made questions for:

- Executive Overview;
- Business KPIs;
- Sales & Project Performance;
- Land & Investment;
- Organization;
- Legal & Compliance.

Select a question to insert it into the composer.

### 3.4. Review answers

Always check:

- the conclusion;
- numeric values;
- evidence references;
- source name;
- data timestamp;
- assumptions;
- uncertainty.

Do not use an AI answer as a final legal opinion, property valuation or investment
approval.

---

## 4. Dashboard

Open **Dashboard**.

![Dashboard overview](./images-en/03-dashboard-overview.png)

The Dashboard provides summary cards for:

- Legal Entities;
- Projects;
- Active Units;
- Land & Investment Deals;
- Knowledge Sources;
- Total profiles;
- Total surveys.

### 4.1. Portfolio data shortcuts

Each card links to the related module:

- Legal Entities;
- Projects & Inventory;
- Unit Inventory;
- Land & Investment Deals;
- Business KPIs.

### 4.2. Knowledge base health

The Knowledge Base Health panel shows:

- Search index health;
- Ready for search;
- Processing;
- Pending;
- Failed;
- Searchable sections;
- audience;
- content approval;
- version history;
- effective dates.

If processing or failure counts are not zero, open Processing & Indexing Jobs
or Knowledge Sources.

### 4.3. Use the live summary

Check the “live portfolio summary” timestamp before relying on a decision.

If a value looks unexpected:

1. Open the related module.
2. Check filters.
3. Open the source record.
4. Check freshness and quality status.

---

## 5. Executive Overview

Open **Executive Overview**.

![Executive Overview](./images-en/04-executive-overview.png)

The latest executive brief includes:

- brief title;
- as-of date;
- Published status;
- headline;
- Key changes;
- Key risks;
- Decisions needed;
- Actions to take.

### 5.1. Key changes

Key changes show actual value, target value and variance.

Examples:

- cash collected above plan;
- overdue receivables above threshold;
- project cost above plan.

### 5.2. Key risks

Each risk shows:

- description;
- severity;
- responsible team.

Authorized users can select **Create risk review**.

### 5.3. Decisions needed

The decisions section lists items that require approval or owner confirmation.

Authorized users can select **Create decision action**.

### 5.4. Actions to take

Each action shows:

- title;
- status;
- description;
- owner;
- priority;
- due date;
- resolution summary when resolved.

Status filter buttons are:

- All;
- Open;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

---

## 6. Investment Pipeline

Open **Investment Pipeline**.

![Investment Pipeline](./images-en/05-investment-pipeline.png)

The table shows:

- Opportunity;
- Legal Entity;
- Project Status;
- Verification;
- Asking Price;
- Responsible Team;
- scenario count;
- report count.

Select an opportunity name or eye button to open detail.

### 6.1. Opportunity Analysis

![Opportunity Analysis modal](./images-en/19-opportunity-analysis-modal.png)

The modal shows:

- opportunity name and code;
- status and verification;
- address;
- asking price;
- land area;
- legal entity;
- responsible team.

Tabs:

- Investment scenarios;
- Investment reports;
- Map.

### 6.2. Investment scenarios

Scenario colors:

- **Base:** blue;
- **Downside:** red;
- **Upside:** green.

A scenario can include:

- assumptions;
- Exit Value;
- Asking Price;
- Finance Rate;
- Holding Years;
- Development Cost;
- Estimated Margin Pct;
- Estimated Total Cost;
- Estimated Nominal Margin;
- Indicative Price Ceiling.

Scenario outputs are demonstrations and not professional valuation or final
investment approval.

### 6.3. Investment reports

Reports can contain:

- quality summary;
- source snapshot;
- citations;
- reviewer;
- generated date;
- status and version.

Check citations and source snapshots before using a report.

### 6.4. Map

The Map tab uses coordinates or address information to display the opportunity
location.

---

## 7. Project & Sales Performance

Open **Project & Sales Performance**.

![Project & Sales Performance](./images-en/06-project-sales-performance.png)

The page provides:

- active projects;
- total units;
- available units;
- units in the sales pipeline;
- sell-through rate;
- unit sales funnel;
- portfolio sales ranking;
- priority actions.

### 7.1. Select a project

Use the project selector to update the project view.

The current snapshot shows:

- project name;
- project status;
- location;
- snapshot date;
- unit sales position.

### 7.2. Unit sales position

Status categories include:

- Available;
- Reserved;
- Contracted;
- Sold;
- On hold;
- Failed.

If totals do not match Unit Inventory, open Unit Inventory and verify each
record.

### 7.3. Sales actions

Priority actions may include:

- activate a focused sales campaign;
- review units on hold;
- follow up reserved units;
- coordinate handover;
- review sold units;
- resolve KPI quality issues;
- view customer profiles;
- compare with investment opportunities.

Use these actions only after assigning an owner and confirming the required
follow-up.

### 7.4. Portfolio sales ranking

The ranking table compares:

- total units;
- available units;
- units in sales pipeline;
- sell-through rate;
- inventory status.

Do not evaluate a project using one KPI only. Check legal status, project
progress and data quality.

---

## 8. Projects & Inventory

Open **Projects & Inventory**.

![Projects & Inventory](./images-en/07-projects-inventory.png)

Use this module to manage project records and inventory context.

Project records can include:

- project code;
- project name;
- location;
- project status;
- sales approval status;
- legal entity;
- unit summary;
- metadata.

Use search and filters before opening a project record.

---

## 9. Unit Inventory

Open **Unit Inventory**.

![Unit Inventory](./images-en/08-unit-inventory.png)

A unit record can include:

- project;
- unit code;
- unit type;
- bedrooms;
- net/gross area;
- list price;
- inventory status;
- price version;
- sales or hold history.

Before updating a unit:

1. Verify the project.
2. Verify the unit code.
3. Verify type and bedroom count.
4. Verify price and price version.
5. Select a valid inventory status.
6. Save and refresh.

Keep project, unit and sales lead data consistent.

---

## 10. Land & Investment Deals

Open **Land & Investment Deals**.

![Land & Investment Deals](./images-en/09-land-investment-deals.png)

An opportunity record can include:

- opportunity code;
- name;
- address;
- land area;
- asking price;
- legal entity;
- responsible team;
- status;
- verification;
- scenarios;
- reports.

Select the opportunity name or eye button to open Opportunity Analysis.

---

## 11. Customer Profile

Open **Customer Profile**.

![Customer Profile](./images-en/10-customer-profiles.png)

The directory summarizes:

- All profiles;
- Prospective customers;
- Customers;
- Other profiles.

### 11.1. Filter profiles

Search by:

- name;
- email;
- phone;
- profile ID.

Filter by:

- profile type;
- profile status;
- project.

### 11.2. Profile types

- Lead;
- Customer;
- Partner;
- Employee;
- Anonymous.

### 11.3. Profile detail

Open a profile to review:

- contact information;
- profile kind/status;
- budget;
- bedroom preference;
- linked project;
- transaction or lead stage;
- recent activity.

Do not disclose PII outside the authorized scope.

---

## 12. Surveys

Open **Surveys**.

![Surveys](./images-en/11-surveys.png)

Surveys can collect:

- housing needs;
- budget;
- preferred unit type;
- viewing feedback;
- partner feedback;
- internal service feedback.

Workflow:

1. Select a survey.
2. Check status and version.
3. Review the Markdown/schema.
4. Publish or generate a QR when authorized.
5. Monitor responses.
6. Link relevant responses to profiles or leads.

Do not edit submitted answers. Create a new version or follow the audit process.

---

## 13. Business KPIs

Open **Business KPIs**.

![Business KPIs](./images-en/12-business-kpis.png)

Each KPI can include:

- metric code;
- metric name;
- actual value;
- target;
- variance;
- unit;
- currency;
- as-of date;
- snapshot version;
- data status;
- quality status.

Status meanings:

- Fresh: recently updated;
- Stale: outdated;
- Partial: incomplete;
- Conflict: source disagreement;
- Failed: calculation or ingestion failed.

Check source and snapshot details before using a KPI in a decision.

---

## 14. Legal Entities

Open **Legal Entities**.

![Legal Entities](./images-en/13-legal-entities.png)

The module manages:

- legal entity code;
- legal name;
- status;
- parent/subsidiary relationship;
- projects;
- opportunities;
- responsibility scope.

Legal Entity data should match approved organizational records.

Do not change ownership or relationship data without authorized verification.

---

## 15. Knowledge Sources

Open **Knowledge Sources**.

![Knowledge Sources](./images-en/14-knowledge-sources.png)

Knowledge Sources provide documents and searchable content for LEO AI and
public knowledge chat.

Available controls can include:

- Upload document;
- Add a knowledge source;
- Extract content;
- Create search vectors;
- Ready for search;
- Ask LEO;
- View processing jobs.

### 15.1. Create or upload a source

1. Select Add or Upload.
2. Check name and source type.
3. Check audience and approval status.
4. Submit for review if required.
5. Wait for extraction/indexing.
6. Verify Ready for search.
7. Test with a real question.

Do not publish PII, confidential commercial information or unapproved documents.

---

## 16. Processing & Indexing Jobs

Open **Processing & Indexing Jobs**.

![Processing & Indexing Jobs](./images-en/15-processing-indexing-jobs.png)

The screen shows:

- work type;
- resource type;
- resource ID;
- external run ID;
- status;
- progress;
- start/completion time.

If a job remains pending or processing:

1. Refresh.
2. Check the external run ID.
3. Check Dagster or system logs.
4. Avoid duplicate uploads while the original job is running.

---

## 17. Activity & Audit

Open **Activity & Audit**.

![Activity & Audit](./images-en/16-activity-audit.png)

Audit records show:

- actor;
- action;
- entity type;
- entity ID;
- request ID;
- work run;
- before/after hashes;
- detail;
- occurred-at time.

Use Activity & Audit to verify:

- governance transitions;
- management action changes;
- knowledge source updates;
- user or permission changes;
- work run associations.

---

## 18. Role Permissions

Open **Role Permissions** if authorized.

![Role Permissions](./images-en/17-role-permissions.png)

Review:

- role;
- view permission;
- manage permission;
- tenant scope;
- scoped role access.

Permission changes should follow duty separation and approval policy.

---

## 19. User Management

Open **User Management** if authorized.

![User Management](./images-en/18-user-management.png)

Manage:

- username;
- display name;
- role;
- status;
- tenant;
- custom permissions.

Create a user:

1. Select Add user.
2. Enter tenant and username.
3. Enter display name and password.
4. Select role.
5. Save.
6. Sign in with the new account and verify menu visibility.

Do not send production passwords through insecure channels.

---

## 20. Public Knowledge Chat

Public Knowledge Chat does not require an internal Dashboard account.

Example URL:

```text
https://leobot.example.com/knowledge/public-project-01?tenant=enterprise_demo
```

### 20.1. Desktop view

![Public Knowledge desktop](./images-en/21-public-knowledge-desktop.png)

The public page includes:

- LEO branding;
- verified-document status;
- 5W1H prompt chips;
- chat history;
- Evidence Sources;
- message composer;
- language selector;
- new conversation button.

### 20.2. Chat and evidence

![Public Knowledge chat and evidence](./images-en/22-public-knowledge-chat.png)

To chat:

1. Enter a question.
2. Press Enter or select Send.
3. Read the answer.
4. Open Evidence Sources if shown.
5. Continue with a 5W1H prompt or custom question.

The screenshot example asks for the bedrooms, area and reference price of
A-0601 and shows the evidence reference.

### 20.3. 5W1H prompts

- **What:** main content;
- **Who:** stakeholders or users;
- **When:** dates and deadlines;
- **Where:** location or scope;
- **Why:** purpose or rationale;
- **How:** process or method.

### 20.4. Mobile view

![Public Knowledge mobile view](./images-en/23-public-knowledge-mobile.png)

On mobile:

- chat is the primary content;
- only the message area scrolls;
- the composer stays near the bottom;
- 5W1H prompts remain easy to tap;
- the refresh button is prominent;
- the LEO logo reloads the current public page.

Public chat answers use approved and effective public documents.

---

## 21. Management actions

Management actions connect executive brief risks or decisions to assigned work.

![Create management action modal](./images-en/20-management-action-modal.png)

### 21.1. Create an action

In Executive Overview:

1. Select **Create risk review** or **Create decision action**.
2. Enter title and description.
3. Set owner and owner unit.
4. Set priority.
5. Set due date.
6. Select **Create management action**.

### 21.2. Action status

Status values:

- Open;
- Assigned;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

Available transitions:

- Open → Assigned → In progress → Resolved;
- In progress → Blocked → In progress;
- Open/Assigned/In progress/Blocked → Cancelled.

Terminal states:

- Resolved;
- Cancelled.

### 21.3. Edit

Select **Edit** to change:

- title;
- description;
- owner;
- owner unit;
- priority;
- due date.

An action title cannot be empty.

### 21.4. Resolve

Select **Resolve**, enter a resolution summary and confirm.

The system stores:

- resolved_at;
- resolution;
- actor;
- audit event.

### 21.5. Cancel

Select **Cancel** only after confirming the action is no longer required.
Cancelled actions remain visible for audit.

### 21.6. Filter actions

Use:

- All;
- Open;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

The count shows visible actions over total actions.

---

## 22. Daily CEO workflow

Before an executive meeting:

- [ ] Open Dashboard and verify portfolio totals.
- [ ] Open Executive Overview.
- [ ] Review Key changes.
- [ ] Review Key risks.
- [ ] Review Decisions needed.
- [ ] Assign owners and due dates.
- [ ] Open Investment Pipeline.
- [ ] Compare Base, Downside and Upside scenarios.
- [ ] Open Project & Sales Performance.
- [ ] Review unit inventory and sell-through.
- [ ] Review customer and lead information.
- [ ] Review Knowledge Sources and processing status.
- [ ] Review Activity & Audit.

---

## 23. Troubleshooting

| Symptom | Recommended action |
|---|---|
| Menu item is missing | Check role, view/manage permission and sign-in session |
| Modal does not open | Close the current modal, refresh or sign in again |
| Action cannot be created | Check title and executive-brief manage permission |
| Resolve is rejected | Enter a resolution summary |
| Status cannot change | Check allowed status transition |
| Public source is missing | Check slug, tenant, approval and effective date |
| KPI looks wrong | Check source snapshot, quality status and snapshot version |
| Job does not finish | Check work run, external run ID and Dagster logs |
| Profile list is empty | Clear filters and check profile type/status |
| Session expired | Sign in again; never share session IDs |
| AI answer lacks evidence | Narrow source scope and provide project/time context |
| Map does not load | Check address, coordinates and network access |
| Scenario price looks unreliable | Use the scenario only as a simulation and verify valuation |
