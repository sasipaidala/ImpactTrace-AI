# User guide

## Connect and inspect code

Select **Repositories**, choose GitHub or ZIP upload, and start a scan. A public repository usually needs only its URL. Private access uses a read-scoped credential for the specific request. Use the snapshot selector to switch branches or revisions you have already scanned.

Open **Architecture Intelligence** under **Understand**. Pick **Modules** to inspect relationships between packages and modules, **Symbols** for individual components, or **API map** for endpoints and their direct connections. The Dependencies metric on Overview and legacy dependency bookmarks open Symbols in Grid by default. Choose Hierarchy for a layered arrangement. Layout does not measure risk.

Search by identifier, label or source path. Filter by component type in Symbols and by relationship type in any view. The graph shows up to 32 matches per page or 100 when expanded. Use the minimap to select a card, pan or zoom. Inspect direct links, inferred versus resolved evidence and example two-step paths. Missing static evidence does not rule out runtime use. **Export report** opens a choice of architecture or dependency reports for the selected snapshot.

Use **Code explorer** to browse files and jump to discovered functions or classes. Press Ctrl+K or Cmd+K to search screens and symbols.

## Simulate or review a change

Run **Impact analysis** on a component, file or uploaded unified diff. In **What-if simulator**, edit a temporary copy and review its proposed changes alongside the base source. Inspect depth, direct and indirect paths, the score breakdown and suggested checks. **Pull requests** accepts a PR number, single commit or base and head comparison for a connected GitHub repository.

## Investigate and report

Select the deployed snapshot, upload logs, and optionally enter a deployment time in UTC. Open a group under **Incidents** to inspect timestamped records and candidates. Match commit paths to traceback evidence and validate the likely cause outside the analyzer. Generate an incident, architecture, dependency, impact, PR or combined report under **Reports**.

## Administration

An administrator can read the latest 100 audit event names and times under **System**. The API enforces this permission. The page does not expose account-management controls.

## Troubleshooting

- If a GitHub scan is rejected, verify repository permissions, the reference, archive size and GitHub API quota.
- If data is empty, verify the selected snapshot and filters.
- If a proposed edit fails, use the returned Python line number to fix its syntax.
- If the deployed backend is waking up, retry after the cold start.
- If the UI is unreachable locally, check the terminal server URLs, the allowed Origin and port restrictions in the current environment.
