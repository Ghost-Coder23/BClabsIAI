# Chairman Access and First Run

## First launch

1. Start the application with Docker Compose.
2. Create the first staff administrator from the repository root:

   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```

3. Enter a username, email address and strong password. This account is the initial Chairman account.
4. Open http://localhost:3000 and sign in with that username and password.

The login page accepts staff accounts only. Ordinary Django users cannot sign in to the executive command centre.

## What is available after sign-in

- Command Centre: live department and agent counts.
- AI Workforce: browse the seeded department structure and create agent definitions.
- Django Admin: manage platform records at http://localhost:8000/admin/.

The initial migration seeds the eleven BC Labs departments. You can create agents immediately after signing in.

## Session security

- The browser uses Django's server-side session cookie; it does not store the password or a long-lived API token.
- Login and logout are CSRF protected.
- API requests include credentials and the CSRF token.
- The registry and command-summary endpoints require a Django staff account.
- Sensitive budget-policy access, budget reconciliation, agent-execution approval/rejection, development-change approval/rejection, service-plan pricing changes, subscription creation/changes, invoice issuance and CRM lead conversion into a client account require Chairman authority.
- Chairman authority is granted to Django superusers or staff users explicitly assigned to the Django **Chairman** group.
- Financial record access (invoices, payments, subscriptions and ledger entries) is restricted to superusers, Chairman-group staff and staff in the **Finance Officer** group. Finance Officers can prepare draft invoices and verify payments; they cannot issue invoices or change subscriptions/pricing without Chairman authority.
- To delegate Chairman approval authority, create a group named `Chairman` in Django Admin, then add only the trusted staff user(s) who may exercise those approvals. Do not add ordinary administrators or client users.
- To grant finance access, create a group named `Finance Officer` and add only designated finance staff. Do not grant this group Chairman approval authority.
- A user in the Chairman group must also have `is_staff=True`; group membership alone is not sufficient.
- The initial Chairman account should use a unique strong password and should remain a superuser.

## Important limitation

This is a first separation of high-impact approvals from ordinary staff access, not the final enterprise role system. Department-specific permissions, finance-role separation and fine-grained project ownership remain on the security roadmap.
