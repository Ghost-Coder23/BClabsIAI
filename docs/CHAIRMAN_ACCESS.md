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
- The initial Chairman account should use a unique strong password.

## Important limitation

The current login gate is a first secure staff-access layer, not the final enterprise role system. Fine-grained Chairman, Administrator, Department Manager, Finance and Client roles will be added before client-facing workspaces are enabled.
