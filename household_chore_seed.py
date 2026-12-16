from household_chores import (
    initialize_chores,
    household_today
)


# Title, category, estimated minutes, reminder time.

DAILY = [
    ("Make beds", "Bedrooms", 5, None),
    ("Wash dishes or empty dishwasher", "Kitchen", 10, None),
    ("Wipe kitchen counters", "Kitchen", 5, None),
    ("Wipe dining table and high chair", "Kitchen", 5, None),
    ("Sweep kitchen floor as needed", "Kitchen", 5, None),
    ("Pick up toys", "Organization", 5, None),
    ("Put away clutter", "Organization", 5, None),
    ("Check indoor trash cans", "Waste", 3, None),
    ("Reset kitchen before bed", "Kitchen", 10, None),
]

WEEKLY = {
    0: [
        ("Wash and replace bedding", "Bedrooms", 20, None),
        ("Vacuum all bedrooms", "Bedrooms", 15, None),
        ("Dust bedroom furniture", "Bedrooms", 10, None),
        ("Take trash bins to the curb", "Waste", 5, "19:00"),
    ],
    1: [
        ("Bring trash bins back in", "Waste", 5, "17:00"),
        ("Clean all three toilets", "Bathrooms", 15, None),
        ("Clean bathroom sinks and mirrors", "Bathrooms", 15, None),
        ("Clean showers and bathtub", "Bathrooms", 20, None),
        ("Take recycling bin to the curb", "Waste", 5, "19:00"),
    ],
    2: [
        ("Bring recycling bin back in", "Waste", 5, "17:00"),
        ("Clean microwave", "Kitchen", 5, None),
        ("Wipe appliance exteriors", "Kitchen", 10, None),
        ("Clean stovetop and backsplash", "Kitchen", 10, None),
        ("Check refrigerator for expired food", "Kitchen", 5, None),
    ],
    3: [
        ("Dust living room furniture", "Living areas", 10, None),
        ("Vacuum living room and stairs", "Living areas", 15, None),
        ("Wipe down handrails", "Living areas", 5, None),
        ("Clean downstairs half-bathroom", "Bathrooms", 10, None),
    ],
    4: [
        ("Sweep and mop hard floors", "Floors", 20, None),
        ("Vacuum hallway carpets", "Floors", 10, None),
        ("Wash bathroom towels", "Laundry", 10, None),
        ("Disinfect frequently touched surfaces", "Cleaning", 10, None),
    ],
    5: [
        ("Catch up on laundry", "Laundry", 20, None),
        ("Organize child's toys", "Organization", 10, None),
        ("Declutter entryway", "Organization", 10, None),
        ("Tidy closets as needed", "Organization", 15, None),
    ],
    6: [
        ("Plan meals for the upcoming week", "Planning", 15, None),
        ("Review grocery requirements", "Planning", 10, None),
        ("Review upcoming family calendar", "Planning", 5, None),
        ("Tidy the house for Monday", "Organization", 15, None),
    ],
}


# Title, category, estimated minutes, day of month,
# renter maintenance inspection flag.

MONTHLY = [
    ("Check HVAC air filter", "Maintenance", 5, 1, 1),
    ("Check for leaks under sinks", "Maintenance", 5, 3, 1),
    ("Clean dishwasher filter", "Kitchen", 10, 5, 0),
    ("Run washer cleaning cycle", "Laundry", 5, 7, 0),
    ("Clean garbage disposal if equipped", "Kitchen", 10, 9, 0),
    ("Clean baseboards", "Cleaning", 20, 12, 0),
    ("Clean inside refrigerator", "Kitchen", 20, 15, 0),
    ("Dust ceiling fans", "Cleaning", 15, 18, 0),
    ("Test smoke and CO alarms", "Maintenance", 5, 21, 1),
    ("Check for moisture or mold", "Maintenance", 10, 25, 1),
]


# Spread quarterly chores throughout each quarter.

QUARTERLY = [
    ("Clean interior windows", "Cleaning", 30, 10, 1, 0),
    ("Deep-clean oven", "Kitchen", 30, 20, 1, 0),
    ("Vacuum beneath furniture", "Cleaning", 20, 10, 2, 0),
    ("Inspect dryer vent for warning signs", "Maintenance", 10, 10, 3, 1),
]


def seed_household_chores(conn, today=None):

    initialize_chores(conn)

    marker = conn.execute("""
        SELECT 1
        FROM household_chore_settings
        WHERE key = 'starter_routine_v1'
    """).fetchone()

    if marker:
        return 0

    today = today or household_today()

    def add(
        title, category, minutes, frequency,
        weekday=0, month_day=1, quarter_month=1,
        reminder=None, maintenance=0
    ):

        key = (
            title.lower()
            .replace("'", "")
            .replace(" ", "-")
        )

        conn.execute("""
            INSERT OR IGNORE INTO household_chore_templates (
                seed_key,
                title,
                category,
                frequency,
                weekday,
                month_day,
                quarter_month,
                estimated_minutes,
                reminder_time,
                maintenance_check,
                start_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            key,
            title,
            category,
            frequency,
            weekday,
            month_day,
            quarter_month,
            minutes,
            reminder,
            maintenance,
            today.isoformat()
        ))

    for title, category, minutes, reminder in DAILY:

        add(
            title, category, minutes, "daily",
            reminder=reminder
        )

    for weekday, chores in WEEKLY.items():

        for title, category, minutes, reminder in chores:

            add(
                title, category, minutes, "weekly",
                weekday=weekday,
                reminder=reminder
            )

    for title, category, minutes, day, maintenance in MONTHLY:

        add(
            title, category, minutes, "monthly",
            month_day=day,
            maintenance=maintenance
        )

    for title, category, minutes, day, month, maintenance in QUARTERLY:

        add(
            title, category, minutes, "quarterly",
            month_day=day,
            quarter_month=month,
            maintenance=maintenance
        )

    conn.execute("""
        INSERT INTO household_chore_settings(key, value)
        VALUES ('starter_routine_v1', 'installed')
    """)

    return (
        len(DAILY)
        + sum(len(items) for items in WEEKLY.values())
        + len(MONTHLY)
        + len(QUARTERLY)
    )
