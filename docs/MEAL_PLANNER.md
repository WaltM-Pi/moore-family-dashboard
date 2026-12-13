# Moore Family Hub - Meal Planning System

## Development Status

Feature-complete milestone: December 13, 2026

## Overview

The Moore Family Hub meal planning system is a
self-hosted application designed to simplify family
meal preparation, recipe management, and grocery shopping.

The application runs on a Raspberry Pi 3 Model B
using Python, Flask, SQLite, and vanilla JavaScript.

## Features

### Weekly Meal Planner

- Interactive weekly dinner planning
- Ingredient management
- Automatic meal photographs
- AI-assisted meal suggestions
- Individual and weekly grocery transfers

### Family Recipe Book

- Create, edit, delete, and search recipes
- Recipe categories and favorites
- Recipe photograph management
- Preparation and cooking times
- Cooking instructions and family notes
- Automatic serving-size calculations
- Natural fraction quantity input
- Schedule recipes directly into the meal planner
- Import scheduled meals as reusable recipes

### Smart Grocery Management

- Automatic ingredient consolidation
- Compatible measurement conversion
- Duplicate contribution prevention
- Purchased quantity reconciliation
- Outstanding requirement calculations
- Archived purchase history
- Automatic grocery generation from recipes
- Preservation of unrelated grocery items

### Smart Meal Replacement

- Explicit replacement confirmation
- SHA-256 meal-state fingerprints
- Optimistic concurrency protection
- SQLite transaction-based updates
- Transaction rollback on failure
- Compatible purchase-credit preservation
- Obsolete grocery requirement removal
- Shared grocery contribution reconciliation

### Accessibility

- Responsive desktop and mobile interfaces
- Installable Progressive Web Application
- Private remote access through Tailscale
- Live grocery list synchronization
- Touch-friendly controls

## Architecture

The system uses modular components to separate
recipe management, ingredient normalization,
quantity calculations, scheduling, and grocery
reconciliation.

The frontend communicates with Flask REST APIs.

SQLite provides persistent relational storage.

Database transactions protect multi-step updates
from partial completion.

## Testing

Verified automated checks:

| Test suite | Passed |
|------------|--------|
| Recipe API | 17 |
| Recipe photographs | 19 |
| Recipe scaling | 25 |
| Recipe scheduling | 18 |
| Scheduling integration | 39 |
| Grocery lifecycle | 10 |
| Purchase reconciliation | 12 |
| Weekly groceries | 10 |
| JavaScript meal import | 17 |
| Total | 167 |

All listed checks passed.

The photograph test helper explicitly closes its
multipart input stream to prevent resource warnings.

Integration tests use temporary databases.
Some integration tests require the local application
database schema but do not copy family records.

## Hardware Health Baseline

Raspberry Pi 3 Model B:

- CPU temperature: 32.7 C
- Available memory: 740 MiB
- Total available system memory: 920 MiB
- Flask resident memory: approximately 40 MiB
- Available storage: 25 GB
- Filesystem utilization: 11 percent
- Swap utilization: zero
- Throttling status: 0x0
- Database integrity: OK
- Foreign key violations: zero

These figures represent a point-in-time development
measurement, not a formal load test.

## Security and Data Protection

- Private Tailscale network access
- Parameterized SQL queries
- Server-side input validation
- Transactional database updates
- Explicit destructive-action confirmations
- Image upload validation
- Image metadata removal
- Local database recovery backups

## Known Limitations

- Meal planner currently supports one dinner per date.
- Existing meals do not store original serving counts.
- Unrecognized measurements may require manual review.
- Purchase credits are associated with individual meals.
- Dedicated touchscreen optimization remains pending.
- Automatic service startup and recovery remain pending.
- Voice assistant integration remains pending.
- Comprehensive production load testing remains pending.

## Milestone

The meal planning system is feature-complete for its
initial release.

Further enhancements should be evaluated after
real-world family use.
