# Marketing Campaign Operations

The Marketing workspace supports internal campaign planning and audience selection.

## Current capabilities

- Campaign briefs with channel, objective, subject/headline, body, planned budget and status.
- Channels: Email, WhatsApp, LinkedIn, Facebook, Website and Other.
- Audience selection from CRM leads and registered client accounts.
- Recipient tracking records with selected/queued/sent/delivered/opened/clicked/replied/bounced/failed states.
- Staff-only campaign and recipient APIs.

## Important limitation

No external delivery connector is currently configured. Creating a campaign, selecting recipients, or changing its internal status does not send a message. Delivery statuses must not be marked as sent or delivered unless a connected provider confirms that state. WhatsApp, email and social publishing integrations, consent/unsubscribe management, scheduling workers, campaign analytics and attribution remain future work.

## API

- /api/marketing/campaigns/
- /api/marketing/recipients/
- Filter recipients by campaign using ?campaign={id}.
