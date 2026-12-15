# Security and data handling

This guide is intended for a single user's loopback server. It exposes read-only
place data without accounts. It has no public editing, admin or cloud history API.
Keep the raw extracts, reviews and credentials outside the web root. The backend
serves the React build and reads the selected bundle. Run it under a user with
read-only access to published data. Use a separate publisher to create new versions.
Treat a manifest and its author as a trust boundary. A digest detects changed files
but cannot authenticate a compromised publisher.

## Visitor choices

- Saving a place keeps its ID, name and category in this browser on this origin.
  The six most recent places live in memory until reload. Open **Saved · Recent**
  in the list and choose **Clear saved and recent places** to erase both lists.
- Search and map selection work without device permission. Only **Use my location**
  requests a point. The guide sends coordinates to its backend for distance sorting.
  **More filters → Clear filters** clears the point and question and cancels pending
  client work. It cannot recall data already received by another service.
- Map tiles load from OpenStreetMap by default and reveal the viewed area and IP.
  Switch them off under **Location & map privacy** to stop future tile requests.
  The browser remembers that preference on this origin when storage is available.
  Following directions opens Google Maps or Apple Maps with the destination.
- Online question classification requires a separate confirmation. Keep personal
  details out of questions. Address detection is best effort. Review and edit
  the exact text before confirming. The app retains no account history. Ordinary request
  processing is in memory. External providers have their own retention practices.

## Operator responsibilities

The local launcher disables access logs. The API removes query strings from Uvicorn
access records and marks responses no-store. Disable body and query logging in any
proxy, monitoring or error reporting service. The AI routes share a process-local
budget of 6 requests per client per fixed minute, 100 per fixed 24-hour window and
3 concurrent requests. The client counter uses salted digests renewed each minute.
POST requests require a declared length of at most 8192 bytes.

Before public deployment, enforce identity and quotas at a trusted gateway, use TLS,
restrict proxy forwarding, review data redistribution terms and monitor snapshot
freshness. Each worker has independent counters that reset on restart. Apply
repository access rules separately. Review changes to ingestion, release workflows
and credential handling before publishing.

Report suspected exposures privately to the maintainers via the repository's
private vulnerability report option if available, or direct course contact.
Revoke exposed tokens at the provider immediately and replace the encrypted file.
Never paste secrets, exact locations or private logs into public issues. For public
place corrections, provide the public place name, branch and source URL in an issue.
