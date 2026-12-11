# Changelog

## 1.0.0 - 2026-12-06

Initial release.

* WordPress theme inventory audit over a themes CSV
  export: inactive themes still installed beyond the
  active theme, its parent, one default Twenty theme,
  and --allow-inactive (default 1) more, themes not
  updated in more than --stale-months (default 12),
  themes with an available update, child themes whose
  parent theme is missing, an active theme whose tested
  up to version lags --wp-version (default 7.1), no
  default fallback theme installed, duplicate theme
  slugs ignoring case, themes requiring a WordPress
  version newer than the installed one, and premium or
  custom themes with no update source and no update in
  the stale window, plus bad data.
* A risk-ranked per-theme table (one row per distinct
  slug, ranked by errors, then warnings, then slug,
  with a high, medium, or clean risk label) and a
  status summary counting active, inactive, parent,
  and fallback themes, plus per-rule counts.
* Thresholds are strict: a theme updated exactly
  --stale-months ago passes, a version equal to latest
  passes, tested up to equal to --wp-version passes,
  and a requirement equal to --wp-version passes.
  Staleness is measured in calendar months, with the
  day clamped to the end of the month when the target
  month is shorter.
* Judgment calls: the inactive check exempts the
  active theme, its parent, and the newest inactive
  Twenty theme as the fallback, and beyond those the
  first --allow-inactive inactive themes, again the
  most recently updated, are allowed; an inactive
  theme with customizations recorded gets a note to
  export them before deleting; a fallback theme is any
  theme whose slug starts with "twenty",
  case-insensitively, and an active Twenty theme
  counts as a fallback; a premium or custom theme
  that is stale gets the premium-no-update-source
  warning instead of the generic stale-theme warning,
  and needs a last updated date to run; version
  comparison splits on dots, strips a leading "v",
  and compares leading digits numerically, padding
  the shorter side with zeros, so 1.0 equals 1.0.0
  and 1.10 is newer than 1.9; a blank latest version
  means no update is known and the update check is
  skipped silently; a blank source is treated as
  wordpress.org; "wordpress" and "wp.org" count as
  wordpress.org; the tested up to check applies to
  the active theme only; the audit does not flag an
  inventory with no active theme; the risk table
  groups by slug, so duplicate rows share one table
  row with their findings combined.
* Data quality checks: duplicate slugs compared
  case-insensitively, malformed rows, missing theme
  slugs and names, invalid versions, dates, active
  flags, installs counts, sources, and customizations
  flags. A row with a bad version, date, flag, or
  installs value is reported and still audited on the
  fields that did parse; a row with the wrong number
  of fields or no slug is reported and skipped; a row
  with a slug but no name is reported and still
  audited, using the slug as its display name.
* Text and --json output, --out file output, --as-of,
  --stale-months, --wp-version, and --allow-inactive
  flags, CSV input from a file argument or stdin, and
  a --check CI gate that exits 1 on errors (and on
  warnings with --strict).
* Zero dependencies, Python 3.9 or newer.
