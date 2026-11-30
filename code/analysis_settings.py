"""Shared analysis settings for eligibility and fixed baseline-leader selection."""

BASELINE_YEARS = tuple(range(2017, 2022))


def baseline_period():
    """Describe the configured years without maintaining a second year range."""
    years = sorted(BASELINE_YEARS)
    if years == list(range(years[0], years[-1] + 1)):
        return f"FY{years[0]}-{years[-1]}" if len(years) > 1 else f"FY{years[0]}"
    return ", ".join(f"FY{year}" for year in years)
