# wp-theme-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/wp-theme-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/wp-theme-doctor/issues)

A zero-dependency Python CLI that audits a WordPress
theme inventory CSV export for the theme hygiene
problems Site Health and hardening guides flag:
inactive themes still installed on the server, themes
not updated in 12 months, themes with an available
update, child themes whose parent theme is missing, an
active theme whose tested up to version lags the
installed WordPress version, no default fallback theme
installed, duplicate theme slugs, themes requiring a
WordPress version newer than the installed one, and
premium or custom themes with no update source and no
update in 12 months, plus bad data. It also prints a
risk-ranked per-theme table and a status summary
counting active, inactive, parent, and fallback themes,
so a site owner can see which themes are the risk
before deleting anything.

WordPress powers about 39 percent of all websites, and
Patchstack counted 11,334 new ecosystem vulnerabilities
in 2025, 9 percent of them in themes, 46 percent with no
fix at disclosure, and a 5-hour median from disclosure
to first exploit attempt for heavily exploited flaws.
WordPress Site Health itself flags inactive themes with
"You should remove inactive themes", and hardening
guides say to delete unused themes while keeping the
active theme, its parent, and one current default theme
as a fallback, because inactive theme PHP still sits on
the server and can be called directly by an attacker.
Scanners such as Wordfence, Patchstack, and WPScan run
live inside WordPress or paid dashboards and need site
access and an API token, so this tool audits the theme
inventory offline, before anything is touched, and
ranks what to clean first.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install wp-theme-doctor
```

Or run it straight from the source checkout:

```bash
python3 wp_theme_doctor.py examples/themes.csv
```

## Input format

A CSV export with a header row, one row per theme.
Columns used: `theme_name` (or `theme`, `name`), `slug`
(or `theme_slug`), `version` (or `current_version`),
`latest_version` (or `latest`, `newest_version`),
`active` (or `active_flag`, `is_active`), `parent_slug`
(or `parent`, `parent_theme`), `last_updated` (or
`last_updated_date`, `updated`, `last_modified`,
`modified`, `updated_date`), `active_installs` (or
`installs`, `active_install_count`), `requires_wp` (or
`requires_wordpress`, `requires_wp_version`, `requires`),
`tested_up_to` (or `tested_up_to_wp`, `tested`,
`tested_up_to_wp_version`), `author`, `source` (or
`theme_source`), and `customizations` (or
`customizations_flag`, `has_customizations`, `customized`).
Extra columns are ignored, so a full theme inventory
export works as-is. A UTF-8 BOM header is handled. Only
`slug` is required; the other columns are optional, and
the checks that need a missing column are skipped.

The `active` and `customizations` columns accept yes, y,
true, 1, and on as yes, and no, n, false, 0, off, and
none as no. An empty flag field is treated as no,
matching how WordPress treats a missing flag column.

The `source` column holds wordpress.org, premium, or
custom. `wordpress`, `wp.org`, and `wordpress.org` all
count as wordpress.org, and a blank source is treated
as wordpress.org, the common case for an export that
omits the column.

## Checks

| Rule | Severity | What it flags |
| ---- | -------- | ------------- |
| inactive-theme | error | Theme installed but not active, beyond the active theme, its parent, one default Twenty theme, and `--allow-inactive` (default 1) more |
| missing-parent | error | Child theme whose parent slug is not installed |
| requires-newer-wp | error | Theme requires a WordPress version newer than `--wp-version` (default 7.1) |
| duplicate-slug | error | Theme slug already used, ignoring case |
| no-fallback-theme | error | No default Twenty theme installed |
| malformed-row | error | Row with the wrong number of fields, skipped |
| missing-theme-slug | error | Row with no theme slug, skipped |
| missing-theme-name | error | Theme with no theme name recorded, still audited |
| invalid-version | error | Version, latest version, requires, or tested up to value that is not a readable version number |
| invalid-date | error | Last updated date that cannot be read |
| invalid-active | error | Active value that is not a readable yes or no |
| invalid-installs | error | Active installs count that is not a non-negative whole number |
| invalid-source | error | Source that is not wordpress.org, premium, or custom |
| invalid-customizations | error | Customizations value that is not a readable yes or no |
| stale-theme | warning | wordpress.org theme not updated in more than `--stale-months` (default 12) |
| update-available | warning | Theme version behind its latest version |
| tested-up-to-lag | warning | Active theme tested up to a WordPress version behind `--wp-version` |
| premium-no-update-source | warning | Premium or custom theme not updated in more than `--stale-months`, with no wordpress.org update source |

## Example: sample audit

```bash
python3 wp_theme_doctor.py examples/themes.csv --as-of 2026-12-06
```

```
ERROR [invalid-version] bad-version: version 'banana' is not a readable version number, so the update check was skipped for this theme
ERROR [invalid-date] bad-date: last_updated 'not-a-date' is not a readable date
ERROR [invalid-active] weird-active: active 'maybe' is not a readable yes or no value, so the theme was treated as not active
ERROR [invalid-source] bad-source: source 'marketplace' is not wordpress.org, premium, or custom, so the theme was treated as wordpress.org
ERROR [malformed-row] row 28: row has 3 fields but the header has 13, so the row was skipped
ERROR [missing-theme-slug] row 29: row has no theme slug, so it was skipped
ERROR [missing-theme-name] noname-theme: theme noname-theme has no theme name recorded, so the slug is used as its display name
ERROR [invalid-installs] bad-installs: active_installs 'many' is not a valid non-negative whole number, so the installs count is unknown for this theme
ERROR [invalid-customizations] bad-custom: customizations 'perhaps' is not a readable yes or no value, so the theme was treated as having no customizations
ERROR [inactive-theme] twentytwentyfour: theme twentytwentyfour is installed but not active, so it should be removed from the server
ERROR [inactive-theme] hello-elementor: theme hello-elementor is installed but not active, so it should be removed from the server
ERROR [inactive-theme] divi: theme divi is installed but not active, so it should be removed from the server
ERROR [inactive-theme] avada: theme avada is installed but not active, so it should be removed from the server
ERROR [inactive-theme] oceanwp: theme oceanwp is installed but not active, so it should be removed from the server
ERROR [inactive-theme] generatepress: theme generatepress is installed but not active, so it should be removed from the server
ERROR [inactive-theme] storefront: theme storefront is installed but not active, so it should be removed from the server
ERROR [inactive-theme] flatsome: theme flatsome is installed but not active, so it should be removed from the server
ERROR [inactive-theme] enfold: theme enfold is installed but not active, so it should be removed from the server; it has customizations recorded, so export them before deleting
ERROR [inactive-theme] neve: theme neve is installed but not active, so it should be removed from the server
ERROR [inactive-theme] kadence: theme kadence is installed but not active, so it should be removed from the server
ERROR [inactive-theme] blocksy: theme blocksy is installed but not active, so it should be removed from the server
ERROR [inactive-theme] OceanWP: theme OceanWP is installed but not active, so it should be removed from the server
ERROR [inactive-theme] sydney: theme sydney is installed but not active, so it should be removed from the server
ERROR [inactive-theme] customizr: theme customizr is installed but not active, so it should be removed from the server
ERROR [inactive-theme] hestia: theme hestia is installed but not active, so it should be removed from the server
ERROR [inactive-theme] zakra: theme zakra is installed but not active, so it should be removed from the server
ERROR [inactive-theme] colormag: theme colormag is installed but not active, so it should be removed from the server
ERROR [inactive-theme] bad-version: theme bad-version is installed but not active, so it should be removed from the server
ERROR [inactive-theme] bad-date: theme bad-date is installed but not active, so it should be removed from the server
ERROR [inactive-theme] weird-active: theme weird-active is installed but not active, so it should be removed from the server
ERROR [inactive-theme] bad-source: theme bad-source is installed but not active, so it should be removed from the server
ERROR [inactive-theme] noname-theme: theme noname-theme is installed but not active, so it should be removed from the server
ERROR [inactive-theme] bad-installs: theme bad-installs is installed but not active, so it should be removed from the server
ERROR [inactive-theme] exact-wp: theme exact-wp is installed but not active, so it should be removed from the server
ERROR [inactive-theme] bad-custom: theme bad-custom is installed but not active, so it should be removed from the server
ERROR [inactive-theme] astra-child-two: theme astra-child-two is installed but not active, so it should be removed from the server
WARNING [tested-up-to-lag] astra-child: active theme is tested up to WordPress 7.0, behind the installed WordPress 7.1, so it may not work correctly on this version
WARNING [stale-theme] twentytwentyfour: theme last updated 2025-06-01, 553.0 days ago, more than 12 months ago, so it may be abandoned
WARNING [stale-theme] hello-elementor: theme last updated 2024-03-01, 1010.0 days ago, more than 12 months ago, so it may be abandoned
WARNING [update-available] hello-elementor: theme version 3.0.1 is behind latest version 3.1.0, so an update is available
WARNING [premium-no-update-source] divi: premium or custom theme last updated 2024-01-15, 1056.0 days ago, more than 12 months ago, and it has no wordpress.org update source, so no update channel will ever offer a newer version
WARNING [update-available] oceanwp: theme version 3.5.0 is behind latest version 3.6.1, so an update is available
WARNING [stale-theme] generatepress: theme last updated 2025-05-20, 565.0 days ago, more than 12 months ago, so it may be abandoned
WARNING [stale-theme] storefront: theme last updated 2023-11-01, 1131.0 days ago, more than 12 months ago, so it may be abandoned
WARNING [premium-no-update-source] flatsome: premium or custom theme last updated 2024-06-15, 904.0 days ago, more than 12 months ago, and it has no wordpress.org update source, so no update channel will ever offer a newer version
WARNING [premium-no-update-source] enfold: premium or custom theme last updated 2024-02-10, 1030.0 days ago, more than 12 months ago, and it has no wordpress.org update source, so no update channel will ever offer a newer version
ERROR [requires-newer-wp] woodmart: theme requires WordPress 7.2, newer than the installed WordPress 7.1, so it cannot run correctly
WARNING [update-available] kadence: theme version 1.2.0 is behind latest version 1.3.0, so an update is available
ERROR [missing-parent] blocksy: child theme needs parent theme blocksy-parent, which is not installed, so the child theme cannot load
WARNING [stale-theme] customizr: theme last updated 2025-12-05, 366.0 days ago, more than 12 months ago, so it may be abandoned
ERROR [duplicate-slug] OceanWP: theme slug 'OceanWP' is already used by theme oceanwp, so the two rows are the same theme recorded twice

Themes: 31, findings: 51, errors: 39, warnings: 12
Active: 1, inactive: 30, parents: 1, children: 3, fallback themes: 2
Inactive themes: 27, stale themes: 5, updates available: 3, missing parents: 1, tested-up-to lag: 1, requires newer WP: 1, premium no update source: 3, duplicate slugs: 1, no fallback theme: 0, bad data: 9

Theme risk table:
theme                        version active      updated findings   risk
OceanWP                        3.5.0     no   2026-10-01        4   high
Bad Customizations             1.0.0     no   2026-11-01        2   high
Bad Date                       1.0.0     no    (unknown)        2   high
Bad Installs                   1.0.0     no   2026-11-01        2   high
Bad Source                     1.0.0     no   2026-11-01        2   high
Bad Version                (unknown)     no   2026-11-01        2   high
Blocksy                        2.0.0     no   2026-10-20        2   high
noname-theme                   1.0.0     no   2026-11-01        2   high
Weird Active                   1.0.0     no   2026-11-01        2   high
Hello Elementor                3.0.1     no   2024-03-01        3   high
Customizr                      4.4.0     no   2025-12-05        2   high
Divi                          4.25.0     no   2024-01-15        2   high
Enfold                         6.0.0     no   2024-02-10        2   high
Flatsome                      3.18.0     no   2024-06-15        2   high
GeneratePress                  3.4.0     no   2025-05-20        2   high
Kadence                        1.2.0     no   2026-11-12        2   high
Storefront                     4.6.0     no   2023-11-01        2   high
Twenty Twenty-Four               1.3     no   2025-06-01        2   high
Astra Child Two                1.0.0     no   2026-11-02        1   high
Avada                         7.11.0     no   2026-11-20        1   high
ColorMag                       3.0.0     no    (unknown)        1   high
Exact WP                       1.0.0     no   2026-11-01        1   high
Hestia                         3.1.0     no   2026-11-05        1   high
Neve                           3.8.0     no   2026-11-01        1   high
Sydney                         2.0.0     no   2025-12-06        1   high
WoodMart                       7.4.0     no   2026-11-25        1   high
Zakra                          2.1.0     no   2026-11-08        1   high
Astra Child                    1.4.2    yes   2026-11-28        1 medium
Astra                          4.9.0     no   2026-11-15        0  clean
Twenty Twenty-Five               1.2     no   2026-11-10        0  clean
```

The sample file holds 33 rows. Two are skipped (row 28 is
malformed, row 29 has no theme slug), so 31 themes are
audited: 1 active and 30 inactive, with 1 parent theme,
3 child themes, and 2 fallback themes. The headline cases
are Blocksy, a child theme whose parent blocksy-parent is
not installed; WoodMart, which requires WordPress 7.2
against an installed 7.1; OceanWP, recorded twice under
the slugs oceanwp and OceanWP; and Enfold, a customized
inactive theme that must be exported before deleting.
WoodMart is the one inactive theme the default
`--allow-inactive 1` allowance keeps, because it is the
most recently updated inactive theme, so it has no
inactive-theme error, only the requires-newer-wp error.
The two boundary rows pass on purpose: Sydney was updated
exactly 12 months before the audit date, and Hestia is
at its latest version.

## Example: clean run

`examples/clean.csv` holds four healthy themes: the active
child theme and its parent, the Twenty Twenty-Five
fallback, and one extra inactive theme inside the default
allowance. It passes at the default "now" on 2026-12-06
as well as with the pinned date.

```bash
python3 wp_theme_doctor.py examples/clean.csv --as-of 2026-12-06
```

```

Themes: 4, findings: 0, errors: 0, warnings: 0
Active: 1, inactive: 3, parents: 1, children: 1, fallback themes: 1
Inactive themes: 0, stale themes: 0, updates available: 0, missing parents: 0, tested-up-to lag: 0, requires newer WP: 0, premium no update source: 0, duplicate slugs: 0, no fallback theme: 0, bad data: 0

Theme risk table:
theme                        version active      updated findings   risk
Astra                          4.9.0     no   2026-11-15        0  clean
Astra Child                    1.4.2    yes   2026-11-28        0  clean
Neve                           3.8.0     no   2026-11-01        0  clean
Twenty Twenty-Five               1.2     no   2026-11-10        0  clean

All themes clean.
```

## Example: warnings only

`examples/warnings-only.csv` holds the active theme with
three warnings and nothing else: it is stale, it has an
update available, and it is tested up to WordPress 7.0
against an installed 7.1. That is 3 findings, 0 errors,
3 warnings. It passes `--check` and fails
`--check --strict`.

```bash
python3 wp_theme_doctor.py examples/warnings-only.csv --as-of 2026-12-06 --check
```

```
WARNING [stale-theme] astra-child: theme last updated 2025-05-20, 565.0 days ago, more than 12 months ago, so it may be abandoned
WARNING [update-available] astra-child: theme version 1.4.0 is behind latest version 1.4.2, so an update is available
WARNING [tested-up-to-lag] astra-child: active theme is tested up to WordPress 7.0, behind the installed WordPress 7.1, so it may not work correctly on this version

Themes: 3, findings: 3, errors: 0, warnings: 3
Active: 1, inactive: 2, parents: 1, children: 1, fallback themes: 1
Inactive themes: 0, stale themes: 1, updates available: 1, missing parents: 0, tested-up-to lag: 1, requires newer WP: 0, premium no update source: 0, duplicate slugs: 0, no fallback theme: 0, bad data: 0

Theme risk table:
theme                        version active      updated findings   risk
Astra Child                    1.4.0    yes   2025-05-20        3 medium
Astra                          4.9.0     no   2026-11-15        0  clean
Twenty Twenty-Five               1.2     no   2026-11-10        0  clean
```

Exit code 0 with `--check`, exit code 1 with
`--check --strict`.

## Example: flag variations

Lengthening the stale window to 24 months clears the
three newest stale warnings:

```bash
python3 wp_theme_doctor.py examples/themes.csv --as-of 2026-12-06 \
  --stale-months 24
```

```
Themes: 31, findings: 48, errors: 39, warnings: 9
Active: 1, inactive: 30, parents: 1, children: 3, fallback themes: 2
Inactive themes: 27, stale themes: 2, updates available: 3, missing parents: 1, tested-up-to lag: 1, requires newer WP: 1, premium no update source: 3, duplicate slugs: 1, no fallback theme: 0, bad data: 9
```

Raising the installed WordPress version to 7.2 clears
the WoodMart requires error:

```bash
python3 wp_theme_doctor.py examples/themes.csv --as-of 2026-12-06 \
  --wp-version 7.2
```

```
Themes: 31, findings: 50, errors: 38, warnings: 12
Active: 1, inactive: 30, parents: 1, children: 3, fallback themes: 2
Inactive themes: 27, stale themes: 5, updates available: 3, missing parents: 1, tested-up-to lag: 1, requires newer WP: 0, premium no update source: 3, duplicate slugs: 1, no fallback theme: 0, bad data: 9
```

Allowing 30 inactive themes clears every inactive-theme
error:

```bash
python3 wp_theme_doctor.py examples/themes.csv --as-of 2026-12-06 \
  --allow-inactive 30
```

```
Themes: 31, findings: 24, errors: 12, warnings: 12
Active: 1, inactive: 30, parents: 1, children: 3, fallback themes: 2
Inactive themes: 0, stale themes: 5, updates available: 3, missing parents: 1, tested-up-to lag: 1, requires newer WP: 1, premium no update source: 3, duplicate slugs: 1, no fallback theme: 0, bad data: 9
```

## Flags

```bash
python3 wp_theme_doctor.py themes.csv [options]
cat themes.csv | python3 wp_theme_doctor.py
```

| Flag | Default | Meaning |
| ---- | ------- | ------- |
| `csv_file` | stdin | CSV file to audit, or `-` to read stdin |
| `--stale-months` | 12 | A theme not updated in more than this many months is a warning |
| `--wp-version` | 7.1 | Installed WordPress version, for the tested up to and requires checks |
| `--sort` | `findings` | Order only the risk table by `findings`, `updated` (oldest first, unknown last), or `name` (case-insensitive) |
| `--allow-inactive` | 1 | Inactive themes allowed beyond the active theme, its parent, and one default fallback theme |
| `--as-of` | now | Date to compare last updated dates against |
| `--json` | off | Emit JSON instead of text |
| `--check` | off | Exit 1 when any error is found |
| `--strict` | off | With `--check`, also exit 1 on warnings |
| `--out` | none | Write the report to a file instead of stdout |

Exit codes: 0 means the audit ran and, with `--check`,
no error was found; 1 means `--check` found an error
(or a warning with `--strict`); 2 means the input, the
`--as-of` date, or a flag value could not be read.

## Judgment calls

* The inactive check exempts the active theme, its
  parent, and one default Twenty theme, the fallback.
  The fallback is the newest inactive Twenty theme by
  last updated date, ties broken by slug, because the
  most recently updated default theme is the current
  one. Beyond those exempt themes, the first
  `--allow-inactive` inactive themes (default 1), again
  the most recently updated, are allowed, and each
  further inactive theme is an error. The allowance
  exists so a site can keep one extra inactive theme,
  for example one under evaluation, without failing.
  An inactive theme with customizations recorded gets a
  note in its message to export the customizations
  before deleting.
* A fallback theme is any theme whose slug starts with
  "twenty", case-insensitively. If the active theme is
  itself a Twenty theme, a default theme is installed,
  so the no-fallback check passes, and an inactive
  Twenty theme is still exempted as the fallback
  candidate.
* Staleness is measured in calendar months, not days:
  a theme is stale when its last updated date is before
  the audit date minus `--stale-months` months, with the
  day clamped to the end of the month when the target
  month is shorter. A theme updated exactly
  `--stale-months` ago passes. Dates are compared as
  datetimes, so a date-only value means midnight UTC at
  the start of that day.
* A premium or custom theme that is stale gets the
  premium-no-update-source warning instead of the
  generic stale-theme warning, because the specific
  rule (no wordpress.org update channel and no update
  in the window) replaces the generic one. It needs a
  last updated date to run; without one, neither rule
  fires. A premium or custom theme updated within the
  window is clean.
* Version comparison splits on dots, strips a leading
  "v", and compares the leading digits of each segment
  numerically, padding the shorter side with zeros, so
  1.0 equals 1.0.0 and 1.10 is newer than 1.9. A version
  with no leading digits at all, such as "banana", is
  invalid. A blank version is an invalid-version error,
  and the update check is skipped for that theme. A
  blank latest version means no update is known, so the
  update check is skipped silently, which is the normal
  case for premium and custom themes with no update
  feed. A theme whose version is ahead of its latest
  version is not flagged.
* The tested up to check applies to the active theme
  only, since only the theme in use has to run on the
  installed WordPress version. Tested up to equal to
  `--wp-version` passes. A blank tested up to value
  means the check cannot run, so it is skipped.
* A theme requiring a WordPress version newer than
  `--wp-version` is an error. A requirement equal to
  `--wp-version` passes. A blank requirement means the
  check cannot run, so it is skipped.
* A blank source is treated as wordpress.org, the
  common case for an export that omits the column.
  "wordpress", "wp.org", and "wordpress.org" all count
  as wordpress.org. Any other non-blank source is an
  invalid-source error, and the theme is then treated
  as wordpress.org for the stale and premium checks.
* A child theme is any theme with a non-empty parent
  slug. Its parent passes when a theme with that slug
  is installed, whatever its status. A missing parent
  is an error.
* Duplicate slugs are compared case-insensitively with
  surrounding whitespace stripped. Each duplicate is
  reported once, on the later row. The risk table groups
  by slug, so duplicate rows share one table row with
  their findings combined.
* The audit does not flag an inventory with no active
  theme. WordPress always has one, and the checks that
  need the active theme simply do not run.
* An invalid active flag is an error, and the theme is
  treated as not active. An invalid installs value is
  an error, and the installs count is unknown. An
  invalid customizations flag is an error, and the
  theme is treated as having no customizations.
* Rows with a bad version, date, flag, or installs
  value are reported as findings and still audited on
  the fields that did parse, so one bad row never
  crashes the run. A row with the wrong number of
  fields, or with no slug, is reported and skipped. A
  row with a slug but no name is reported and still
  audited, using the slug as its display name. When the
  name column itself is absent from the header, the
  slug is the display name and no missing-name finding
  is raised.
* Dates are parsed defensively: ISO 8601 with or without
  a timezone, plus common day/month/year forms. A naive
  date is read as UTC.

## Tests

105 tests, covering every check, the boundary cases
(theme updated exactly 12 months before the audit date
passes and 12 months plus 1 day fails, child theme with
its parent present passes and a missing parent fails,
version equal to latest passes, tested up to equal to
`--wp-version` passes, requires equal to `--wp-version`
passes, a theme updated exactly `--stale-months` ago
passes), malformed rows, the sample files with their
exact counts, and the CLI exit codes.

```bash
python3 -m unittest discover -s tests
python3 -m pytest tests/
```
