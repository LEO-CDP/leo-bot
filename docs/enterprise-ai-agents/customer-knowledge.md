# VS CODE IMPLEMENTATION PROMPT
# LEO Real Estate — Customer Knowledge / Survey Management

Act as a Senior Full-Stack Engineer and Software Architect.

Implement a complete, production-ready **Survey Management module** for LEO Real Estate Knowledge Hub.

The implementation must cover:

1. PostgreSQL database schema and migrations.
2. Backend APIs.
3. Markdown-based survey definition and parser.
4. Dynamic survey form renderer.
5. Public/internal survey submission.
6. PostgreSQL persistence.
7. Survey response management.
8. Survey analytics and reporting.
9. Raw Markdown and raw response viewer.
10. Integration with the existing LEO application.

Do not build an isolated demo. Integrate into the existing application architecture.

---

# 1. FIRST: INSPECT THE EXISTING PROJECT

Before writing code, inspect the repository and identify:

- Existing backend framework and application entry points.
- Existing frontend framework and routing.
- Existing PostgreSQL connection and database schema.
- Database migration mechanism.
- Authentication and authorization.
- Tenant / organization isolation.
- Existing REST API conventions.
- Existing service and repository patterns.
- Existing error handling and validation.
- Bootstrap 5.3 implementation.
- Existing Bootstrap Icons dependency.
- Existing dashboard and table components.
- Existing logging and audit mechanisms.

Inspect the current Business Knowledge module, especially:

- Overview
- Legal Entities
- Projects & Inventory
- Land & Investment Deals
- Business KPIs
- Approved Sources

Follow existing conventions.

**Important constraints:**

- Do not introduce another backend framework.
- Do not introduce another frontend framework.
- Do not create a second PostgreSQL connection mechanism.
- Reuse existing authentication, authorization and tenant context.
- Do not modify unrelated business modules.
- Do not duplicate existing database entities.
- Do not hardcode mock data in production pages.
- Use the existing application architecture and coding standards.

If the repository already contains relevant Survey, Lead or Customer tables, inspect and reuse them where appropriate.

---

# 2. FEATURE LOCATION AND NAVIGATION

Implement the new feature under:

```text
Customer Knowledge
    |
    +-- Lead
    |
    +-- Customer
    |
    +-- Survey
```

When the user clicks **Customer Knowledge → Survey**, display the Survey Management page.

The sidebar must preserve the existing LEO navigation structure.

The Survey page must visually match the existing Business KPIs page.

## 2.1 UI Design Reference

Follow the supplied Survey Management mockup.

Design characteristics:

- Bootstrap 5.3.
- Existing LEO light theme.
- White content cards.
- Light blue section headers.
- Blue primary action buttons.
- Subtle borders.
- Consistent spacing.
- Responsive layout.
- Bootstrap Icons.
- Same table density and typography as Business KPIs.
- Consistent page header and top navigation.

Do not redesign the entire application.

## 2.2 Survey Management Navigation

Inside the Survey Management page, implement:

| Tab | Purpose |
|---|---|
| Surveys | Manage survey definitions |
| Responses | Review submitted responses |
| Templates | Manage reusable survey templates |
| Analytics | Survey reporting and analytics |
| Settings | Survey configuration |

Implement working functionality for Surveys, Responses, and Analytics.

Templates and Settings may be implemented incrementally, but their navigation and routing should be prepared correctly.

---

# 3. FUNCTIONAL REQUIREMENTS

## 3.1 Survey Management

Administrators must be able to:

- Create a survey.
- Edit an existing survey.
- Save a survey as Draft.
- Preview a survey.
- Publish a survey.
- Unpublish or archive a survey.
- Duplicate a survey.
- View survey versions.
- View raw Markdown source.
- Copy the public survey URL.
- View response statistics.

Survey statuses:

```text
draft
published
archived
```

Do not allow respondents to access unpublished or archived surveys.

## 3.2 Survey Fields

Each survey should contain:

| Field | Description |
|---|---|
| ID | UUID |
| Code | Unique survey identifier |
| Name | Survey name |
| Description | Short description |
| Type | Assessment, Business, Customer, Feedback, Research |
| Status | Draft, Published, Archived |
| Markdown Content | Raw survey definition |
| Parsed Schema | Normalized JSON schema |
| Version | Current published version |
| Created By | User ID |
| Updated By | User ID |
| Created At | Timestamp |
| Updated At | Timestamp |

## 3.3 Survey Question Types

Support:

- text
- email
- tel
- number
- textarea
- radio
- checkbox
- select

Each question should support:

- Stable question ID.
- Label.
- Type.
- Required flag.
- Placeholder.
- Options.
- Help text.
- Optional validation rules.

Example Markdown:

```markdown
# LEO Bot — Cost Assessment

> Enterprise AI requirements assessment.

## A. Data & AI Knowledge Index

### A1. Total data storage volume?
- type: radio
- required: true
- options:
  - Under 10 GB
  - 10–50 GB
  - 50–100 GB
  - 100–500 GB
  - 500 GB–1 TB
  - Over 1 TB

### A2. Data formats
- type: checkbox
- required: true
- options:
  - PDF / Word / Excel
  - Images and scanned documents
  - CRM / ERP
  - Internal databases
```

Use the current documented Markdown format for compatibility.

The parser must support the defined syntax consistently. Do not implement an unrestricted Markdown-to-HTML execution mechanism.

Requirements:

- Validate question IDs.
- Validate input types.
- Validate required metadata.
- Validate selection options.
- Reject duplicate IDs.
- Escape Markdown-derived content.
- Never execute embedded JavaScript or arbitrary HTML.
- Return useful parsing errors with line numbers.

Store both:

1. Original Markdown source.
2. Parsed JSON schema.

The Markdown source is the editable survey definition. The JSON schema is the normalized rendering contract.

---

# 4. SURVEY VERSIONING

Survey versioning is mandatory.

Rules:

1. Creating a survey starts at Draft.
2. Publishing a survey creates an immutable published version.
3. Editing an already published survey must not modify its existing published version.
4. Publishing modifications creates a new version.
5. Previous responses must remain associated with the exact survey version used for submission.
6. Published Markdown must remain available for historical viewing.
7. A survey version must not be deleted if responses reference it.

Example:

```text
LEO Bot Cost Assessment
    |
    +-- Version 1 — Published
    |       |
    |       +-- Response 001
    |       +-- Response 002
    |
    +-- Version 2 — Published
    |       |
    |       +-- Response 003
    |
    +-- Draft Version 3
```

The respondent must always receive the current published version.

---

# 5. POSTGRESQL DATABASE DESIGN

Create migrations following the existing database migration convention.

Inspect existing database tables and naming patterns before implementing.

Use UUID primary keys where consistent with the existing system.

Use JSONB for flexible answers and parsed schema storage.

Use transactions for publishing surveys and submitting responses.

## 5.1 Table: customer_surveys

Stores the master survey entity.

Suggested structure:

```sql
CREATE TABLE customer_surveys (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    code VARCHAR(120) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    survey_type VARCHAR(50) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'draft',
    current_version INTEGER NOT NULL DEFAULT 0,
    created_by UUID,
    updated_by UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (tenant_id, code)
);
```

Add appropriate constraints and foreign keys based on actual existing user and tenant tables.

## 5.2 Table: customer_survey_versions

Stores immutable published versions and editable draft snapshots.

```sql
CREATE TABLE customer_survey_versions (
    id UUID PRIMARY KEY,
    survey_id UUID NOT NULL REFERENCES customer_surveys(id),
    version INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'draft',
    markdown_content TEXT NOT NULL,
    schema_json JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    created_by UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (survey_id, version)
);
```

Ensure published versions cannot be silently overwritten.

If the existing architecture requires a separate draft content field, design accordingly.

## 5.3 Table: customer_survey_responses

Stores all survey sessions and submissions.

```sql
CREATE TABLE customer_survey_responses (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    survey_id UUID NOT NULL REFERENCES customer_surveys(id),
    survey_version_id UUID NOT NULL
        REFERENCES customer_survey_versions(id),

    response_code VARCHAR(100) NOT NULL,
    respondent_id UUID,
    respondent_name VARCHAR(255),
    respondent_email VARCHAR(255),

    answers_jsonb JSONB NOT NULL DEFAULT '{}'::jsonb,

    status VARCHAR(30) NOT NULL DEFAULT 'in_progress',

    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    submitted_at TIMESTAMPTZ,

    source VARCHAR(50),
    metadata_jsonb JSONB NOT NULL DEFAULT '{}'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Response statuses:

```text
in_progress
submitted
abandoned
```

Do not duplicate personally identifiable information unnecessarily. Respect existing identity and privacy policies.

## 5.4 Indexes

Add indexes for actual query patterns:

```sql
CREATE INDEX idx_customer_surveys_tenant_status
ON customer_surveys(tenant_id, status);

CREATE INDEX idx_customer_survey_versions_survey
ON customer_survey_versions(survey_id, version);

CREATE INDEX idx_customer_survey_responses_survey
ON customer_survey_responses(survey_id, submitted_at);

CREATE INDEX idx_customer_survey_responses_tenant
ON customer_survey_responses(tenant_id, status);

CREATE INDEX idx_customer_survey_responses_answers
ON customer_survey_responses
USING GIN (answers_jsonb);
```

Review index usefulness before applying unnecessary indexes.

Ensure all queries enforce tenant isolation.

---

# 6. BACKEND API IMPLEMENTATION

Follow existing API naming, authentication, validation, response envelopes and error conventions.

The following endpoints define the expected functionality. Adapt prefixes to the existing project conventions.

## 6.1 Survey Management APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/customer-knowledge/surveys` | List surveys |
| POST | `/api/customer-knowledge/surveys` | Create survey |
| GET | `/api/customer-knowledge/surveys/:id` | Get survey details |
| PUT | `/api/customer-knowledge/surveys/:id` | Update draft |
| DELETE | `/api/customer-knowledge/surveys/:id` | Delete eligible draft |
| POST | `/api/customer-knowledge/surveys/:id/publish` | Publish survey |
| POST | `/api/customer-knowledge/surveys/:id/archive` | Archive survey |
| POST | `/api/customer-knowledge/surveys/:id/duplicate` | Duplicate survey |

Support pagination, search, status filters, type filters and sorting.

## 6.2 Markdown APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/customer-knowledge/surveys/:id/markdown` | Retrieve current Markdown |
| PUT | `/api/customer-knowledge/surveys/:id/markdown` | Save Markdown draft |
| GET | `/api/customer-knowledge/surveys/:id/versions/:version/markdown` | Retrieve historical Markdown |

Requirements:

- Return raw Markdown as `text/markdown` when requested.
- Also support JSON responses where necessary.
- Validate Markdown before saving or publishing.
- Never render raw Markdown as trusted executable HTML.

## 6.3 Public Survey APIs

Public surveys may be accessed by customers or internal users.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/public/surveys/:code` | Retrieve published survey |
| POST | `/api/public/surveys/:code/sessions` | Start survey session |
| POST | `/api/public/surveys/:code/sessions/:sessionId/submit` | Submit answers |

Session creation is needed to calculate completion rate and completion time.

Submission requirements:

1. Validate survey is published.
2. Validate the submitted session.
3. Verify the session references the correct survey version.
4. Validate answers against the stored version schema.
5. Reject invalid field IDs and invalid options.
6. Save answers as JSONB.
7. Update response status to `submitted`.
8. Set `submitted_at`.
9. Execute the persistence operation transactionally.
10. Prevent duplicate submissions or unintended resubmission.

Return a response ID and submission confirmation.

Do not trust question definitions sent by the browser. Always validate against the server-side published schema.

## 6.4 Response Management APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/customer-knowledge/surveys/:id/responses` | List responses |
| GET | `/api/customer-knowledge/surveys/:id/responses/:responseId` | Response details |
| GET | `/api/customer-knowledge/surveys/:id/responses/:responseId/raw` | Raw response |
| GET | `/api/customer-knowledge/surveys/:id/responses/:responseId/markdown` | Markdown representation |

Support:

- Pagination.
- Search.
- Submission date filters.
- Status filters.
- CSV export if supported by existing export infrastructure.

Raw response must contain the original answer values and survey version reference.

---

# 7. FRONTEND IMPLEMENTATION

Build the feature using the existing frontend architecture and Bootstrap 5.3.

## 7.1 Survey Management Page

Create:

```text
Customer Knowledge
    |
    +-- Survey
          |
          +-- Surveys
          +-- Responses
          +-- Templates
          +-- Analytics
          +-- Settings
```

### KPI Cards

Display real values from backend APIs:

| KPI | Definition |
|---|---|
| Total Surveys | Number of surveys |
| Total Responses | Number of submitted responses |
| Completion Rate | Submitted sessions / started sessions |
| Avg. Completion Time | Average duration of submitted sessions |

Never use hardcoded KPI numbers.

If no sessions exist, display an appropriate empty state instead of a misleading percentage.

### Survey Table

Implement these columns:

| Column | Description |
|---|---|
| Survey Name | Survey title |
| Code | Unique identifier |
| Type | Assessment / Business / Customer / Feedback / Research |
| Status | Draft / Active / Archived |
| Responses | Submitted response count |
| Completion Rate | Percentage with progress bar |
| Updated At | Last modified timestamp |
| Actions | View / Edit / More |

Features:

- Search by survey name or code.
- Filter by status.
- Filter by survey type.
- Filter by date.
- Server-side pagination.
- Create Survey button.
- Empty and loading states.
- Error handling.

## 7.2 Create / Edit Survey

Create an intuitive survey editor.

Recommended layout:

```text
------------------------------------------------------
Survey Editor
------------------------------------------------------
Survey Information
    Name
    Code
    Type
    Description
    Status

------------------------------------------------------
Editor Tabs
------------------------------------------------------
[ Visual Preview ] [ Markdown Source ]

------------------------------------------------------
Survey Content
------------------------------------------------------
Markdown editor / preview renderer

------------------------------------------------------
Actions
------------------------------------------------------
Save Draft | Preview | Publish
------------------------------------------------------
```

The Markdown source must be editable.

Preview must render the same form structure that respondents will see.

Use the existing editor library if available. Do not add a heavyweight editor dependency without justification.

## 7.3 Respondent Survey Page

Implement a public or authenticated survey page.

Requirements:

- Fetch published survey by code.
- Render fields dynamically from schema JSON.
- Support all documented field types.
- Show required indicators.
- Validate input.
- Support multi-section navigation.
- Preserve values when navigating.
- Show progress.
- Submit answers.
- Show confirmation after successful submission.

On submit:

```text
Respondent
    |
    v
Dynamic Survey Form
    |
    v
Client Validation
    |
    v
POST Submit API
    |
    v
Backend Validation
    |
    v
PostgreSQL Transaction
    |
    v
Submission Confirmation
```

The UI must clearly distinguish:

- Saving progress, if supported.
- Final submission.

A successful submission must only be shown after PostgreSQL persistence succeeds.

## 7.4 Responses Page

Display submitted responses.

Columns:

| Column | Description |
|---|---|
| Response ID | Unique response identifier |
| Respondent | Name, when available |
| Email | Email, when available |
| Status | Submitted / In Progress / Abandoned |
| Started At | Session start time |
| Submitted At | Submission time |
| Duration | Completion time |
| Actions | View / Raw |

Clicking View opens a response detail page.

Response details should display:

- Survey name and version.
- Respondent information, subject to permissions.
- Submission timestamp.
- Questions and submitted answers.
- Multi-select answers.
- Original values.
- Raw response viewer.

## 7.5 Raw Markdown Viewer

Provide two distinct raw views.

### A. Survey Definition Markdown

Display the exact Markdown source used to define the survey version.

Features:

- Read-only view for published versions.
- Editable view for draft versions.
- Syntax highlighting if supported by existing dependencies.
- Copy Markdown.
- Download `.md`.
- View historical versions.

### B. Survey Response Markdown

Provide a generated Markdown representation of a response.

Example:

```markdown
# LEO Bot — Cost Assessment

**Response ID:** 12345
**Survey Version:** 1
**Status:** Submitted

## A. Data & AI Knowledge Index

### A1. Total data storage volume?

100–500 GB

### A2. Data formats

- PDF / Word / Excel
- Images and scanned documents
- CRM / ERP

## Submission Information

- Submitted At: 2026-12-08
- Duration: 12 minutes
```

This representation is generated from the immutable survey version and the stored answer JSONB.

Do not overwrite original answers when generating Markdown.

---

# 8. ANALYTICS AND REPORTING

Implement the Analytics tab using real PostgreSQL data.

## 8.1 Survey Overview

Display:

- Total responses.
- Submitted responses.
- In-progress responses.
- Abandoned responses.
- Completion rate.
- Average completion time.
- Response trend over time.

## 8.2 Question-Level Analytics

Generate reports dynamically from the stored JSON schema and responses.

For `radio`:

- Option distribution.
- Response counts.
- Percentage distribution.

For `checkbox`:

- Selection counts.
- Percentage of submitted responses selecting each option.

For `select`:

- Option distribution.

For `text`, `email`, `tel`, `number`, and `textarea`:

- Response count.
- Raw answer list.
- Appropriate aggregate statistics for numeric values.

Do not calculate meaningless averages for free-text fields.

## 8.3 Report Filters

Support:

- Date range.
- Survey version.
- Survey status where appropriate.
- Response status.
- Relevant tenant context.

## 8.4 Reporting APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/customer-knowledge/surveys/:id/report` | Survey summary |
| GET | `/api/customer-knowledge/surveys/:id/report/questions` | Question-level analytics |
| GET | `/api/customer-knowledge/surveys/:id/report/trends` | Response trends |
| GET | `/api/customer-knowledge/surveys/:id/report.md` | Markdown report |

The Markdown report must be generated server-side from actual report data.

Include:

- Survey metadata.
- Reporting period.
- Response totals.
- Completion rate.
- Question-level summaries.
- Assumptions and calculation definitions.

Do not fabricate report values.

---

# 9. SECURITY AND DATA GOVERNANCE

This module may contain customer and enterprise information.

Implement:

- Existing authentication and authorization.
- Tenant-level data isolation.
- Role-based access control.
- Server-side validation.
- SQL parameterization.
- Rate limiting for public endpoints.
- Secure survey session handling.
- Protection against duplicate submissions.
- Audit logging for administrative actions.
- PII protection.
- Safe Markdown rendering.
- No SQL errors or sensitive server details exposed to clients.

Suggested permissions:

| Role | Permissions |
|---|---|
| CEO / Admin | View surveys, responses and reports |
| Survey Manager | Create, edit, publish and manage surveys |
| Analyst | View responses and reports |
| Respondent | Access published surveys and submit responses |
| IT Admin | Manage system-level settings and access |

Map these permissions to the existing LEO RBAC model rather than implementing a separate authorization system.

Public respondents must not be able to access administrative APIs or other respondents' data.

---

# 10. TESTING REQUIREMENTS

Implement tests following existing project conventions.

### Database

- [ ] Migration up.
- [ ] Migration rollback.
- [ ] Foreign key integrity.
- [ ] Tenant isolation.
- [ ] Version immutability.
- [ ] JSONB persistence.

### Markdown Parser

- [ ] Parse all supported field types.
- [ ] Parse nested options.
- [ ] Validate required fields.
- [ ] Reject duplicate question IDs.
- [ ] Reject invalid input types.
- [ ] Reject invalid selection definitions.
- [ ] Return useful line-specific errors.
- [ ] Prevent unsafe HTML execution.

### Backend APIs

- [ ] Create survey.
- [ ] Save draft.
- [ ] Publish survey.
- [ ] Retrieve published survey.
- [ ] Start survey session.
- [ ] Submit response.
- [ ] Reject duplicate submission.
- [ ] Reject invalid answers.
- [ ] Retrieve response.
- [ ] Retrieve raw Markdown.
- [ ] Generate reports.
- [ ] Enforce tenant authorization.

### Frontend

- [ ] Survey list.
- [ ] Search and filters.
- [ ] Create and edit survey.
- [ ] Markdown editor.
- [ ] Preview renderer.
- [ ] Public survey submission.
- [ ] Response list.
- [ ] Response detail.
- [ ] Raw Markdown view.
- [ ] Analytics.
- [ ] Responsive layout.
- [ ] Loading and error states.

---

# 11. IMPLEMENTATION SEQUENCE

Implement in this order.

## Phase 1 — Database

- Inspect existing schema.
- Design relationships.
- Create migrations.
- Add indexes.
- Verify tenant isolation.

## Phase 2 — Backend Domain and APIs

- Survey repository.
- Survey service.
- Markdown parser.
- Version management.
- Survey CRUD APIs.
- Publish APIs.
- Public submission APIs.
- Response APIs.

## Phase 3 — Frontend Survey Management

- Sidebar navigation.
- Survey Management page.
- KPI cards.
- Survey table.
- Search and filters.
- Create and edit workflow.
- Markdown editor and preview.

## Phase 4 — Public Survey Submission

- Dynamic form renderer.
- Session creation.
- Client validation.
- Submission API integration.
- PostgreSQL persistence.
- Confirmation page.

## Phase 5 — Response and Reporting

- Response list.
- Response detail.
- Raw JSON viewer.
- Survey Markdown viewer.
- Response Markdown viewer.
- Analytics.
- Markdown report export.

## Phase 6 — Testing and Integration

- Integration tests.
- E2E submission tests.
- Authorization tests.
- Tenant isolation tests.
- Performance tests.
- UI consistency review.

---

# 12. DEFINITION OF DONE

The feature is complete when all of the following work end-to-end:

1. An administrator can create a survey.
2. The survey definition can be edited in Markdown.
3. The Markdown can be parsed and previewed.
4. The administrator can save a draft.
5. The administrator can publish a version.
6. A respondent can access the published survey.
7. A respondent can fill in and submit the survey.
8. The submission is persisted successfully in PostgreSQL.
9. The submitted response references the correct survey version.
10. An administrator can view all responses.
11. An administrator can inspect individual answers.
12. An administrator can view raw response data.
13. An administrator can view the original survey Markdown.
14. An administrator can generate a response report.
15. The Analytics page uses actual database data.
16. All administrative operations respect tenant isolation and permissions.
17. The interface follows the existing LEO Bootstrap 5.3 design system.
18. All relevant automated tests pass.

---

# 13. FINAL DELIVERY REQUIREMENTS

Do not stop after generating a technical plan.

Implement the feature in the existing repository.

After implementation:

1. List all created and modified files.
2. Show database migration files.
3. Summarize the database schema.
4. Document all implemented API endpoints.
5. Explain the submission-to-PostgreSQL flow.
6. Explain survey versioning.
7. Explain how reports are calculated.
8. Provide commands to run migrations and tests.
9. Identify incomplete functionality explicitly.
10. Report any architectural assumptions or blockers.

Do not claim a feature is complete if it is only mocked in the UI.

Prioritize a working end-to-end workflow over superficial UI completeness.

**Primary acceptance test:**

Create a survey → Write Markdown → Preview → Save Draft → Publish → Open Public URL → Submit Answers → Verify PostgreSQL Record → View Response → View Raw Markdown → Generate Analytics Report.

All steps must work against the actual application backend and PostgreSQL database.