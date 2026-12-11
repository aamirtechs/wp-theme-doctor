# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a per-source summary table

Title: Show theme counts grouped by source

Description: After the summary lines and before the
theme risk table, print a table grouped by the source
column (source, themes, active themes, inactive themes,
findings), ranked by findings largest first, so a site
owner can see whether the risk sits in wordpress.org,
premium, or custom themes. Themes with a blank source
are already treated as wordpress.org, so they belong in
that row. Findings on a row with no slug, such as a
malformed row, belong to no source and are left out of
the table.

Difficulty: Easy

Acceptance criteria: the table appears in text output
with the correct rows for the sample file
(wordpress.org: 26 themes, 1 active, 25 inactive, 41
findings; premium: 4 themes, 0 active, 4 inactive, 6
findings; custom: 1 theme, 0 active, 1 inactive, 2
findings); JSON output gains a matching `by_source`
list; a test checks the table rows.

## 2. Add an age in days column to the risk table

Title: Show days since last update in the risk table

Description: Add an `age` column to the theme risk
table showing the days from each theme's last updated
date to the audit date, so a site owner can see at a
glance how stale a theme is without reading every
finding. The age is shown as a whole number of days.
A theme with no last updated date shows `(unknown)`.

Difficulty: Easy

Acceptance criteria: the sample file shows storefront
at 1131 days, hello-elementor at 1010 days, and
divi at 1056 days; the column appears in text output
and in JSON as `age_days`; a test checks the ages for
a small hand-built case.

## 3. Add a --sort option for the risk table

Title: Let the risk table sort by updated date or name

Description: Add a `--sort` flag with the values
`findings` (default), `updated`, and `name`, which
changes only the order of the theme risk table rows,
never the findings, the summary counts, or the risk
labels. Sorting by `updated` puts the oldest last
updated date first, with themes that have no last
updated date last; sorting by `name` is alphabetical
by theme name, case-insensitively. An invalid value
is an argument error, exit code 2.

Difficulty: Easy

Acceptance criteria: the sample file with
`--sort updated` shows storefront first; with
`--sort name` it shows Astra first; the default
order is unchanged; the findings and summary lines
are unchanged; a test checks all three orders.

## 4. Warn on themes with no author recorded

Title: Flag themes with a blank author

Description: Add a `missing-author` warning for a
theme whose author column is blank, so an inventory
with anonymous themes is easy to spot before deciding
what to delete. A theme with an author recorded is
not flagged, and a missing author column means the
check is skipped, the same way other checks skip a
missing column.

Difficulty: Easy

Acceptance criteria: a test builds a CSV with one
theme with a blank author and one with an author
recorded; only the blank one gets the warning; the
sample file has an author on every audited theme, so
its counts are unchanged; the README checks table
and CHANGELOG gain the new rule.
