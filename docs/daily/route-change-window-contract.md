# Add route change window contract

<!-- daily-pr-task: route-change-window-contract -->

A gateway route change should carry an explicit maintenance window and approval reference before promotion. This offline contract validates unique route names, timezone-aware start and end timestamps, a positive window, and a non-empty change reference. It does not contact Kong or enforce a calendar.

## Portfolio Value

Adds an explicit approval and timing boundary around gateway route changes, complementing decK diff and promotion safety controls.

## Validation

Run python3 -m unittest discover -s tests and confirm unique referenced timezone-aware windows pass while reversed, duplicate, unzoned, or unreferenced changes fail.
