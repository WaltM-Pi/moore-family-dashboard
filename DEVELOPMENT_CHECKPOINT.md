# Moore Family Hub

## Current checkpoint
Assignment 29Q.6A complete.
All 11 isolated purchase ledger tests passed.
Python compilation passed.
Live database unchanged during testing.

## Purchase behavior
Option A selected:
Unchecking a purchased grocery reverses the
unarchived purchase and restores its outstanding quantity.

## Next assignment
29Q.6B - Purchased quantity reconciliation.

Example:
Meal A requires 3 lbs ground beef.
Meal B requires 1 lb ground beef.
Both are purchased, totaling 4 lbs.
Meal A changes to require 5 lbs.
Only 2 additional lbs should appear as outstanding.

## Remaining development
- Purchased quantity reconciliation
- Partial ingredient selection protection
- Legacy purchase history migration
- Meal deletion and purchase preservation
- Live purchase endpoint testing
- Editable grocery quantities
- Measurement unit dropdown
- Manual grocery category selection
- AI-assisted unfamiliar ingredient recognition
- Final grocery integration tests
- To-do Clear All and Clear Completed
- Optional birthday birth year and age
- Optional anniversary year and milestone
- Holiday visibility settings
- Production database cleanup
- Automatic Flask startup
- Fullscreen touchscreen kiosk
- Final documentation
- Version 1.0 release

## Startup commands
ssh walttm@raspberrypi.local
cd ~/moore-family-dashboard
source .venv/bin/activate
python3 app.py

Dashboard:
http://raspberrypi.local:5000

## Important
Purchase ledger foundation installed and tested.
Quantity-aware reconciliation is not finished.
Do not restart Flask until integration is ready.
Never commit API keys or private family databases.

## Checkpoint 2 - Assignment 32 complete

Implemented since previous checkpoint:
- Purchased quantity reconciliation
- Purchase-aware ingredient transfers
- Automatic recipe reconciliation
- Editable grocery quantities and units
- Touchscreen grocery editor
- Manual category selection
- Atlas AI ingredient recognition and caching
- To-do list cleanup controls
- Birthday age calculations
- Anniversary milestones
- Persistent holiday visibility settings

Target display: 10-inch monitor.

## Resume point
Assignment 33 - Display optimization.

## Remaining before release
- Optimize layout for actual screen resolution
- Final regression and fresh-install testing
- Verify grocery purchase edge cases
- Complete live AI verification
- Back up and remove test data
- Automatic Flask startup
- Fullscreen Chromium kiosk
- Reboot and recovery testing
- GitHub documentation
- Version 1.0 release

Do not delete production data without approval.
Never commit API credentials or family databases.
