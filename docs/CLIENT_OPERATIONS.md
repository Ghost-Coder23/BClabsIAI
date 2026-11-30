# Client Operations: CRM, Accounts and Support

## CRM pipeline

Staff-only API: `/api/crm/leads/`.

Leads track company/contact details, source, stage, estimated USD value, probability, follow-up date and notes. A lead can only be converted after its stage is set to Won. Conversion creates a ClientAccount and links it to the lead; it does not silently create a login or send an invitation.

## Client account setup

1. Create a Django user for the client contact using the secured Django admin.
2. Create a client organization in the internal Clients screen.
3. Assign the existing user to the organization with an Owner, Administrator or Member role.
4. Link the organization's projects to that ClientAccount from project creation.
5. The user signs in through the same secure session login and is routed to `/portal`.

The current release does not send email invitations or password-reset links. The operator must create the user through the secured admin and then grant membership. Do not send passwords over email or store them in notes.

## Tenant isolation

- Client membership is the authorization source for portal access.
- Client project queries filter by active membership and `Project.client_account`.
- Ticket queries filter by the ticket's client account and active membership.
- Client users cannot access staff CRM, internal projects, staff support queues, client administration, AI configuration, or Chairman APIs.
- Client portal messages never include internal notes. A client reply is always stored as public, even if the request attempts to set `is_internal=true`.
- Staff support replies can be public or internal; internal notes are only returned by staff APIs.

## Support workflows

Staff API: `/api/support/tickets/`.

Client API:
- `GET /api/portal/me/`
- `GET /api/portal/projects/`
- `GET|POST /api/portal/tickets/`
- `GET|POST /api/portal/tickets/{id}/messages/`

Tickets have Open, In progress, Waiting for client, Resolved and Closed states and Low, Normal, High and Urgent priorities. Staff can assign tickets, change status and priority, and add private notes. Clients can open tickets against their own organization and linked projects and reply to public conversations.

## Current limitations before production

- Email invitations, password reset and email notifications are not integrated.
- WhatsApp messaging is not integrated.
- Client billing, contracts, invoices, subscription entitlements and payment reconciliation are separate roadmap items.
- Client project access is read-only in the portal; project files, milestones, deliverables and approval workflows still need controlled client-facing endpoints.
- Validate tenant scoping again before adding any new client-facing API.
- Production security, TLS, backups and restore procedures must be independently verified before onboarding real clients.
