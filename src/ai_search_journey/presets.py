"""Demo search questions shared by the Streamlit app and the CLI.

Kept free of Streamlit imports so the CLI can use them without loading the UI.
"""

DEFAULT_COFFEE_QUERY = (
    "Find a coffee shop near Geekdom San Antonio for 6 people "
    "to work together, preferably quiet, and open after 8 PM."
)

DEFAULT_INDIAN_QUERY = (
    "Find an Indian restaurant near Trinity University for 8 students, "
    "open after 9 PM, with vegetarian options."
)

DEFAULT_DENTIST_QUERY = (
    "Find three pediatric dentists near the University of Houston "
    "for a child anxious about dental visits."
)

DEFAULT_XAVIER_QUERY = (
    "Find a Cajun or crawfish restaurant near Xavier University of Louisiana for 6 students, "
    "open after 8 PM. Recommend the top 3."
)

DEFAULT_BALTIMORE_PRIMARY_CARE_QUERY = (
    "Find three primary care practices near Johns Hopkins Hospital in Baltimore "
    "that are open around noon. Compare distance, ratings, reviews, services, and hours, "
    "and explain each choice with citations."
)
DEFAULT_PRIMARY_CARE_QUERY = DEFAULT_BALTIMORE_PRIMARY_CARE_QUERY
DEFAULT_BALTIMORE_QUERY = DEFAULT_BALTIMORE_PRIMARY_CARE_QUERY

DEFAULT_BEACON_COFFEE_QUERY = (
    "Find the best quiet coffee shop near Beacon, NY for six people, "
    "with Wi\u2011Fi and group seating, open after 8 PM. "
    "Compare the top three and recommend one."
)
DEFAULT_HUDSON_VALLEY_QUERY = DEFAULT_BEACON_COFFEE_QUERY
DEFAULT_BEACON_QUERY = DEFAULT_BEACON_COFFEE_QUERY

DEFAULT_BARCELONA_COFFEE_QUERY = (
    "Find a quiet coffee shop near UOC campus in Barcelona for six people, "
    "with Wi\u2011Fi and group seating, open after 8 PM. "
    "Compare the top three and recommend one."
)
DEFAULT_BARCELONA_QUERY = DEFAULT_BARCELONA_COFFEE_QUERY
DEFAULT_UOC_BARCELONA_QUERY = DEFAULT_BARCELONA_COFFEE_QUERY


DEMO_PRESETS: dict[str, tuple[str, str]] = {
    "geekdom-coffee": ("Coffee Shop @ Geekdom", DEFAULT_COFFEE_QUERY),
    "trinity-indian": ("Indian Restaurant @ Trinity", DEFAULT_INDIAN_QUERY),
    "uh-dentist": ("Pediatric Dentist @ UH", DEFAULT_DENTIST_QUERY),
    "xavier-cajun": ("Cajun / Crawfish @ Xavier", DEFAULT_XAVIER_QUERY),
    "baltimore-primary-care": (
        "Primary Care @ Johns Hopkins Baltimore",
        DEFAULT_PRIMARY_CARE_QUERY,
    ),
    "beacon-coffee": (
        "Coffee Shop @ Beacon, NY (Hudson Valley Demo)",
        DEFAULT_BEACON_COFFEE_QUERY,
    ),
    "barcelona-coffee": ("Barcelona Coffee Shop Search", DEFAULT_BARCELONA_COFFEE_QUERY),
}
"""CLI preset key -> (Streamlit preset label, question)."""

DEFAULT_DEMO_PRESET = "geekdom-coffee"
