# Project Delivery, Milestones and Time Tracking

The project workspace supports task boards, agent execution, milestone planning and time entry.

## Milestones

Staff can create milestones for a project, assign an optional owner, set start/due dates, and move milestones through Planned, In progress, Blocked and Completed. Completion timestamps are recorded automatically and cleared if a completed milestone is reopened.

API: /api/milestones/ with optional ?project={id} filter.

## Time tracking

Authenticated staff can record hours against a task. Each entry is attributed to the authenticated user; the client cannot choose another user. Entries require a positive duration no greater than 24 hours and record date, work summary and billable flag.

API: /api/time-entries/ with optional ?project={id} or ?task={id} filter.

## Client visibility

Client portal project summaries expose milestone title, status and due date only. Internal task execution output, agent configuration, time logs and internal project data are not exposed through the client portal.

## Limitations

- No timesheet approval workflow, overtime policy, leave integration or payroll export.
- No invoice generation from billable time entries yet.
- No Gantt chart, dependency graph, resource capacity planning or baseline variance reporting.
