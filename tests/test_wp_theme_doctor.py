"""Tests for wp_theme_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import wp_theme_doctor as wtd

AS_OF = datetime(2026, 12, 6, tzinfo=timezone.utc)

HEADER = ("theme_name,slug,version,latest_version,active,"
          "parent_slug,last_updated,active_installs,requires_wp,"
          "tested_up_to,author,source,customizations\n")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_PATH = os.path.join(BASE_DIR, "examples", "themes.csv")
CLEAN_PATH = os.path.join(BASE_DIR, "examples", "clean.csv")
WARNINGS_PATH = os.path.join(BASE_DIR, "examples", "warnings-only.csv")


def row(name="Neve", slug="neve", version="3.8.0", latest="3.8.0",
        active="no", parent="", updated="2026-11-01",
        installs="400000", requires="6.0", tested="7.1",
        author="ThemeIsle", source="wordpress.org",
        custom="no"):
    """Build one CSV data row."""
    return ",".join((name, slug, version, latest, active, parent,
                     updated, installs, requires, tested, author,
                     source, custom)) + "\n"


ACTIVE_ROW = row(name="Astra Child", slug="astra-child",
                 version="1.4.2", latest="1.4.2", active="yes",
                 parent="astra", updated="2026-11-28",
                 installs="120000", requires="6.5", tested="7.1",
                 author="Astra")
PARENT_ROW = row(name="Astra", slug="astra", version="4.9.0",
                 latest="4.9.0", updated="2026-11-15",
                 installs="1000000", requires="6.2",
                 author="Brainstorm Force")
FALLBACK_ROW = row(name="Twenty Twenty-Five",
                   slug="twentytwentyfive", version="1.2",
                   latest="1.2", updated="2026-11-10",
                   installs="500000", requires="6.7",
                   author="WordPress.org")
BASE_ROWS = ACTIVE_ROW + PARENT_ROW + FALLBACK_ROW


def parse_text(text, as_of=AS_OF):
    """Parse CSV text and return (themes, findings)."""
    return wtd.parse_csv(io.StringIO(text), as_of)


def audit_text(text, as_of=AS_OF, **kwargs):
    """Parse and audit CSV text, returning (themes, findings)."""
    themes, findings = parse_text(text, as_of)
    audit_findings = wtd.audit(themes, as_of, **kwargs)
    findings.extend(audit_findings)
    return themes, findings


def findings_by_rule(findings, rule):
    """Return the findings with the given rule name."""
    return [item for item in findings if item.rule == rule]


def run_cli(argv):
    """Run main with argv, capturing stdout, returning (code, out)."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = wtd.main(argv)
    return code, buffer.getvalue()


class TestParseVersion(unittest.TestCase):
    """Version parsing handles the export forms and rejects junk."""

    def test_plain_version(self):
        self.assertEqual(wtd.parse_version("1.4.2"), (1, 4, 2))

    def test_leading_v(self):
        self.assertEqual(wtd.parse_version("v2.0"), (2, 0))

    def test_beta_suffix(self):
        self.assertEqual(wtd.parse_version("1.0beta"), (1, 0))

    def test_trailing_zero_padding(self):
        self.assertEqual(
            wtd.compare_versions(wtd.parse_version("1.0"),
                                 wtd.parse_version("1.0.0")), 0)

    def test_ten_beats_nine(self):
        self.assertEqual(
            wtd.compare_versions(wtd.parse_version("1.10.0"),
                                 wtd.parse_version("1.9.0")), 1)

    def test_older_version(self):
        self.assertEqual(
            wtd.compare_versions(wtd.parse_version("3.5.0"),
                                 wtd.parse_version("3.6.1")), -1)

    def test_banana_is_invalid(self):
        self.assertIsNone(wtd.parse_version("banana"))

    def test_blank_is_invalid(self):
        self.assertIsNone(wtd.parse_version(""))
        self.assertIsNone(wtd.parse_version(None))

    def test_segment_without_digits_is_zero(self):
        self.assertEqual(wtd.parse_version("1.x"), (1, 0))


class TestParseDate(unittest.TestCase):
    """Date parsing accepts the export formats and rejects junk."""

    def test_iso_date(self):
        self.assertEqual(wtd.parse_date("2026-11-15"),
                         datetime(2026, 11, 15, tzinfo=timezone.utc))

    def test_iso_datetime(self):
        self.assertEqual(
            wtd.parse_date("2026-11-15 10:30:00"),
            datetime(2026, 11, 15, 10, 30, tzinfo=timezone.utc))

    def test_iso_with_z(self):
        self.assertEqual(
            wtd.parse_date("2026-11-15T10:30:00Z"),
            datetime(2026, 11, 15, 10, 30, tzinfo=timezone.utc))

    def test_day_month_year(self):
        self.assertEqual(wtd.parse_date("15/11/2026"),
                         datetime(2026, 11, 15, tzinfo=timezone.utc))

    def test_junk_is_none(self):
        self.assertIsNone(wtd.parse_date("not-a-date"))

    def test_blank_is_none(self):
        self.assertIsNone(wtd.parse_date(""))
        self.assertIsNone(wtd.parse_date(None))


class TestSubtractMonths(unittest.TestCase):
    """Calendar month subtraction clamps to the end of the month."""

    def test_twelve_months(self):
        self.assertEqual(
            wtd.subtract_months(AS_OF, 12),
            datetime(2025, 12, 6, tzinfo=timezone.utc))

    def test_one_month(self):
        self.assertEqual(
            wtd.subtract_months(AS_OF, 1),
            datetime(2026, 11, 6, tzinfo=timezone.utc))

    def test_short_month_clamps(self):
        self.assertEqual(
            wtd.subtract_months(
                datetime(2026, 3, 31, tzinfo=timezone.utc), 1),
            datetime(2026, 2, 28, tzinfo=timezone.utc))

    def test_zero_months(self):
        self.assertEqual(wtd.subtract_months(AS_OF, 0), AS_OF)


class TestParseCsv(unittest.TestCase):
    """CSV parsing reports bad rows and keeps the good ones."""

    def test_empty_input_raises(self):
        with self.assertRaises(ValueError):
            parse_text("")

    def test_missing_slug_column_raises(self):
        with self.assertRaises(ValueError):
            parse_text("theme_name,version\nAstra,1.0\n")

    def test_malformed_row_is_skipped(self):
        text = HEADER + BASE_ROWS + "short_row,1.0.0,no\n"
        themes, findings = parse_text(text)
        self.assertEqual(len(themes), 3)
        malformed = findings_by_rule(findings, "malformed-row")
        self.assertEqual(len(malformed), 1)
        self.assertEqual(malformed[0].severity, "error")
        self.assertIn("row 5", malformed[0].theme)

    def test_missing_slug_is_skipped(self):
        text = HEADER + BASE_ROWS + row(name="No Slug", slug="")
        themes, findings = parse_text(text)
        self.assertEqual(len(themes), 3)
        missing = findings_by_rule(findings, "missing-theme-slug")
        self.assertEqual(len(missing), 1)

    def test_missing_name_is_reported_but_audited(self):
        text = HEADER + BASE_ROWS + row(name="", slug="noname-theme")
        themes, findings = parse_text(text)
        self.assertEqual(len(themes), 4)
        missing = findings_by_rule(findings, "missing-theme-name")
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0].theme, "noname-theme")
        self.assertEqual(themes[-1]["name"], "")

    def test_no_name_column_uses_slug(self):
        header = ("slug,version,latest_version,active,parent_slug,"
                  "last_updated,active_installs,requires_wp,"
                  "tested_up_to,author,source,customizations\n")
        text = header + ("astra-child,1.4.2,1.4.2,yes,astra,"
                         "2026-11-28,120000,6.5,7.1,Astra,"
                         "wordpress.org,no\n")
        themes, findings = parse_text(text)
        self.assertEqual(len(themes), 1)
        self.assertEqual(themes[0]["name"], "astra-child")
        self.assertEqual(
            findings_by_rule(findings, "missing-theme-name"), [])

    def test_invalid_version(self):
        text = HEADER + BASE_ROWS + row(slug="bad-version",
                                        version="banana")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-version")
        self.assertEqual(len(invalid), 1)
        self.assertTrue(themes[-1]["version_invalid"])
        self.assertIsNone(themes[-1]["version"])

    def test_blank_version_is_invalid(self):
        text = HEADER + BASE_ROWS + row(slug="blank-version",
                                        version="")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-version")
        self.assertEqual(len(invalid), 1)
        self.assertIn("blank", invalid[0].message)

    def test_blank_latest_version_is_not_an_error(self):
        text = HEADER + BASE_ROWS + row(slug="no-latest",
                                        latest="")
        themes, findings = parse_text(text)
        self.assertEqual(findings, [])
        self.assertIsNone(themes[-1]["latest_version"])

    def test_invalid_latest_version(self):
        text = HEADER + BASE_ROWS + row(slug="bad-latest",
                                        latest="soon")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-version")
        self.assertEqual(len(invalid), 1)
        self.assertIn("latest version", invalid[0].message)

    def test_invalid_date(self):
        text = HEADER + BASE_ROWS + row(slug="bad-date",
                                        updated="not-a-date")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-date")
        self.assertEqual(len(invalid), 1)
        self.assertIsNone(themes[-1]["last_updated"])

    def test_invalid_active_flag(self):
        text = HEADER + BASE_ROWS + row(slug="weird-active",
                                        active="maybe")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-active")
        self.assertEqual(len(invalid), 1)
        self.assertFalse(themes[-1]["active"])

    def test_invalid_installs(self):
        text = HEADER + BASE_ROWS + row(slug="bad-installs",
                                        installs="many")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-installs")
        self.assertEqual(len(invalid), 1)
        self.assertIsNone(themes[-1]["active_installs"])

    def test_negative_installs_is_invalid(self):
        text = HEADER + BASE_ROWS + row(slug="neg-installs",
                                        installs="-5")
        themes, findings = parse_text(text)
        self.assertEqual(
            len(findings_by_rule(findings, "invalid-installs")), 1)

    def test_invalid_source(self):
        text = HEADER + BASE_ROWS + row(slug="bad-source",
                                        source="marketplace")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-source")
        self.assertEqual(len(invalid), 1)
        self.assertEqual(themes[-1]["source"], "wordpress.org")

    def test_source_aliases(self):
        for alias in ("wordpress", "wp.org", "WordPress.ORG"):
            text = HEADER + BASE_ROWS + row(slug="alias-theme",
                                            source=alias)
            themes, findings = parse_text(text)
            self.assertEqual(themes[-1]["source"], "wordpress.org")
            self.assertEqual(
                findings_by_rule(findings, "invalid-source"), [])

    def test_blank_source_is_wordpress_org(self):
        text = HEADER + BASE_ROWS + row(slug="no-source",
                                        source="")
        themes, findings = parse_text(text)
        self.assertEqual(themes[-1]["source"], "wordpress.org")
        self.assertEqual(
            findings_by_rule(findings, "invalid-source"), [])

    def test_invalid_customizations(self):
        text = HEADER + BASE_ROWS + row(slug="bad-custom",
                                        custom="perhaps")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(
            findings, "invalid-customizations")
        self.assertEqual(len(invalid), 1)
        self.assertFalse(themes[-1]["customizations"])

    def test_invalid_requires_and_tested(self):
        text = HEADER + BASE_ROWS + row(
            slug="bad-requires", requires="later", tested="soon")
        themes, findings = parse_text(text)
        invalid = findings_by_rule(findings, "invalid-version")
        self.assertEqual(len(invalid), 2)
        self.assertIsNone(themes[-1]["requires_wp"])
        self.assertIsNone(themes[-1]["tested_up_to"])

    def test_bom_header_is_handled(self):
        text = "\ufeff" + HEADER + BASE_ROWS
        themes, findings = parse_text(text)
        self.assertEqual(len(themes), 3)
        self.assertEqual(findings, [])


class TestInactiveCheck(unittest.TestCase):
    """The inactive check exempts the kept themes and allows one."""

    def test_active_parent_and_fallback_are_exempt(self):
        themes, findings = audit_text(HEADER + BASE_ROWS,
                                      allow_inactive=0)
        self.assertEqual(
            findings_by_rule(findings, "inactive-theme"), [])

    def test_one_extra_inactive_is_allowed_by_default(self):
        text = HEADER + BASE_ROWS + row()
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "inactive-theme"), [])

    def test_second_extra_inactive_is_flagged(self):
        text = HEADER + BASE_ROWS + row(slug="neve",
                                        updated="2026-11-01") \
            + row(name="GeneratePress", slug="generatepress",
                  updated="2025-05-20")
        themes, findings = audit_text(text)
        inactive = findings_by_rule(findings, "inactive-theme")
        self.assertEqual(len(inactive), 1)
        self.assertEqual(inactive[0].theme, "generatepress")

    def test_allowance_keeps_the_newest_inactive(self):
        text = HEADER + BASE_ROWS \
            + row(name="Old Theme", slug="old-theme",
                  updated="2024-01-01") \
            + row(name="New Theme", slug="new-theme",
                  updated="2026-11-20")
        themes, findings = audit_text(text)
        inactive = findings_by_rule(findings, "inactive-theme")
        self.assertEqual([item.theme for item in inactive],
                         ["old-theme"])

    def test_allow_inactive_zero_flags_every_extra(self):
        text = HEADER + BASE_ROWS + row() + row(
            name="GeneratePress", slug="generatepress",
            updated="2025-05-20")
        themes, findings = audit_text(text, allow_inactive=0)
        inactive = findings_by_rule(findings, "inactive-theme")
        self.assertEqual(
            sorted(item.theme for item in inactive),
            ["generatepress", "neve"])

    def test_newest_twenty_is_the_exempt_fallback(self):
        text = HEADER + BASE_ROWS + row(
            name="Twenty Twenty-Four", slug="twentytwentyfour",
            version="1.3", latest="1.3", updated="2025-06-01")
        themes, findings = audit_text(text, allow_inactive=0)
        inactive = findings_by_rule(findings, "inactive-theme")
        self.assertEqual([item.theme for item in inactive],
                         ["twentytwentyfour"])

    def test_customizations_note_in_inactive_message(self):
        text = HEADER + BASE_ROWS + row(slug="custom-theme",
                                        custom="yes")
        themes, findings = audit_text(text, allow_inactive=0)
        inactive = findings_by_rule(findings, "inactive-theme")
        self.assertEqual(len(inactive), 1)
        self.assertIn("export them before deleting",
                      inactive[0].message)

    def test_no_customizations_note_without_flag(self):
        text = HEADER + BASE_ROWS + row(slug="plain-theme")
        themes, findings = audit_text(text, allow_inactive=0)
        inactive = findings_by_rule(findings, "inactive-theme")
        self.assertEqual(len(inactive), 1)
        self.assertNotIn("customizations", inactive[0].message)


class TestStaleCheck(unittest.TestCase):
    """Staleness uses calendar months, with an exact boundary."""

    def test_updated_exactly_twelve_months_ago_passes(self):
        text = HEADER + BASE_ROWS + row(updated="2025-12-06")
        themes, findings = audit_text(text)
        self.assertEqual(findings_by_rule(findings, "stale-theme"),
                         [])

    def test_updated_twelve_months_plus_one_day_fails(self):
        text = HEADER + BASE_ROWS + row(updated="2025-12-05")
        themes, findings = audit_text(text)
        stale = findings_by_rule(findings, "stale-theme")
        self.assertEqual(len(stale), 1)
        self.assertEqual(stale[0].severity, "warning")

    def test_stale_months_flag_changes_the_window(self):
        text = HEADER + BASE_ROWS + row(updated="2025-06-01")
        themes, findings = audit_text(text, stale_months=24)
        self.assertEqual(findings_by_rule(findings, "stale-theme"),
                         [])
        themes, findings = audit_text(text, stale_months=6)
        self.assertEqual(
            len(findings_by_rule(findings, "stale-theme")), 1)

    def test_blank_last_updated_skips_stale(self):
        text = HEADER + BASE_ROWS + row(updated="")
        themes, findings = audit_text(text)
        self.assertEqual(findings_by_rule(findings, "stale-theme"),
                         [])

    def test_premium_stale_gets_premium_rule_not_stale(self):
        text = HEADER + BASE_ROWS + row(
            slug="divi", source="premium", updated="2024-01-15")
        themes, findings = audit_text(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "premium-no-update-source")), 1)
        self.assertEqual(findings_by_rule(findings, "stale-theme"),
                         [])

    def test_custom_stale_gets_premium_rule(self):
        text = HEADER + BASE_ROWS + row(
            slug="enfold", source="custom", updated="2024-02-10")
        themes, findings = audit_text(text)
        self.assertEqual(
            len(findings_by_rule(
                findings, "premium-no-update-source")), 1)

    def test_premium_recent_is_clean(self):
        text = HEADER + BASE_ROWS + row(
            slug="avada", source="premium", updated="2026-11-20")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(
                findings, "premium-no-update-source"), [])
        self.assertEqual(findings_by_rule(findings, "stale-theme"),
                         [])

    def test_premium_without_date_gets_neither_rule(self):
        text = HEADER + BASE_ROWS + row(
            slug="mystery", source="premium", updated="")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(
                findings, "premium-no-update-source"), [])
        self.assertEqual(findings_by_rule(findings, "stale-theme"),
                         [])


class TestUpdateAvailable(unittest.TestCase):
    """The update check compares versions and skips unknowns."""

    def test_version_behind_latest_warns(self):
        text = HEADER + BASE_ROWS + row(
            slug="kadence", version="1.2.0", latest="1.3.0")
        themes, findings = audit_text(text)
        updates = findings_by_rule(findings, "update-available")
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0].severity, "warning")

    def test_version_equal_to_latest_passes(self):
        text = HEADER + BASE_ROWS + row(
            slug="hestia", version="3.1.0", latest="3.1.0")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "update-available"), [])

    def test_version_ahead_of_latest_passes(self):
        text = HEADER + BASE_ROWS + row(
            slug="beta-theme", version="2.0.0", latest="1.9.0")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "update-available"), [])

    def test_one_dot_zero_equals_one_dot_zero_dot_zero(self):
        text = HEADER + BASE_ROWS + row(
            slug="equal-theme", version="1.0", latest="1.0.0")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "update-available"), [])

    def test_blank_latest_skips_update_check(self):
        text = HEADER + BASE_ROWS + row(slug="no-latest",
                                        latest="")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "update-available"), [])

    def test_invalid_version_skips_update_check(self):
        text = HEADER + BASE_ROWS + row(slug="bad-version",
                                        version="banana")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "update-available"), [])


class TestParentCheck(unittest.TestCase):
    """Child themes need their parent installed."""

    def test_child_with_parent_present_passes(self):
        text = HEADER + BASE_ROWS + row(
            name="Astra Child Two", slug="astra-child-two",
            parent="astra", updated="2026-11-02")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "missing-parent"), [])

    def test_child_with_missing_parent_fails(self):
        text = HEADER + BASE_ROWS + row(
            name="Blocksy", slug="blocksy", parent="blocksy-parent",
            updated="2026-10-20")
        themes, findings = audit_text(text)
        missing = findings_by_rule(findings, "missing-parent")
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0].severity, "error")
        self.assertIn("blocksy-parent", missing[0].message)

    def test_theme_without_parent_is_not_a_child(self):
        themes, findings = audit_text(HEADER + BASE_ROWS)
        self.assertEqual(
            findings_by_rule(findings, "missing-parent"), [])


class TestTestedUpToCheck(unittest.TestCase):
    """The tested up to check applies to the active theme only."""

    def test_active_theme_tested_equal_passes(self):
        themes, findings = audit_text(HEADER + BASE_ROWS)
        self.assertEqual(
            findings_by_rule(findings, "tested-up-to-lag"), [])

    def test_active_theme_tested_behind_warns(self):
        text = HEADER + ACTIVE_ROW.replace(
            "6.5,7.1,", "6.5,7.0,") + PARENT_ROW + FALLBACK_ROW
        themes, findings = audit_text(text)
        lag = findings_by_rule(findings, "tested-up-to-lag")
        self.assertEqual(len(lag), 1)
        self.assertEqual(lag[0].severity, "warning")

    def test_inactive_theme_tested_behind_does_not_warn(self):
        text = HEADER + BASE_ROWS + row(tested="6.0")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "tested-up-to-lag"), [])

    def test_blank_tested_up_to_skips(self):
        text = HEADER + ACTIVE_ROW.replace(
            "6.5,7.1,", "6.5,,") + PARENT_ROW + FALLBACK_ROW
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "tested-up-to-lag"), [])


class TestRequiresCheck(unittest.TestCase):
    """The requires check compares against the installed version."""

    def test_requires_newer_than_installed_fails(self):
        text = HEADER + BASE_ROWS + row(
            slug="woodmart", requires="7.2")
        themes, findings = audit_text(text)
        requires = findings_by_rule(findings, "requires-newer-wp")
        self.assertEqual(len(requires), 1)
        self.assertEqual(requires[0].severity, "error")

    def test_requires_equal_to_installed_passes(self):
        text = HEADER + BASE_ROWS + row(
            slug="exact-wp", requires="7.1")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "requires-newer-wp"), [])

    def test_requires_older_than_installed_passes(self):
        text = HEADER + BASE_ROWS + row(
            slug="old-wp", requires="6.0")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "requires-newer-wp"), [])

    def test_blank_requires_skips(self):
        text = HEADER + BASE_ROWS + row(
            slug="no-requires", requires="")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "requires-newer-wp"), [])

    def test_wp_version_flag_changes_the_comparison(self):
        text = HEADER + BASE_ROWS + row(
            slug="woodmart", requires="7.2")
        themes, findings = audit_text(
            text, wp_version=wtd.parse_version("7.2"))
        self.assertEqual(
            findings_by_rule(findings, "requires-newer-wp"), [])


class TestFallbackCheck(unittest.TestCase):
    """A default Twenty theme must be installed as a fallback."""

    def test_fallback_present_passes(self):
        themes, findings = audit_text(HEADER + BASE_ROWS)
        self.assertEqual(
            findings_by_rule(findings, "no-fallback-theme"), [])

    def test_no_fallback_fails(self):
        text = HEADER + ACTIVE_ROW + PARENT_ROW
        themes, findings = audit_text(text)
        missing = findings_by_rule(findings, "no-fallback-theme")
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0].severity, "error")
        self.assertEqual(missing[0].theme, "inventory")

    def test_active_twenty_theme_counts_as_fallback(self):
        text = HEADER + row(
            name="Twenty Twenty-Five", slug="twentytwentyfive",
            version="1.2", latest="1.2", active="yes", parent="",
            updated="2026-11-10", installs="500000",
            requires="6.7", tested="7.1", author="WordPress.org")
        themes, findings = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "no-fallback-theme"), [])


class TestDuplicates(unittest.TestCase):
    """Duplicate slugs are compared case-insensitively."""

    def test_case_variant_slug_is_a_duplicate(self):
        text = HEADER + BASE_ROWS + row(slug="oceanwp") \
            + row(name="OceanWP Pro", slug="OceanWP")
        themes, findings = audit_text(text)
        duplicates = findings_by_rule(findings, "duplicate-slug")
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0].theme, "OceanWP")

    def test_exact_duplicate_is_flagged_once(self):
        text = HEADER + BASE_ROWS + row(slug="neve") \
            + row(slug="neve")
        themes, findings = audit_text(text)
        duplicates = findings_by_rule(findings, "duplicate-slug")
        self.assertEqual(len(duplicates), 1)

    def test_distinct_slugs_are_not_duplicates(self):
        themes, findings = audit_text(HEADER + BASE_ROWS)
        self.assertEqual(
            findings_by_rule(findings, "duplicate-slug"), [])


class TestRiskTable(unittest.TestCase):
    """The risk table ranks by errors, then warnings, then slug."""

    def test_ranking_and_labels(self):
        text = HEADER + BASE_ROWS \
            + row(slug="blocksy", parent="blocksy-parent",
                  updated="2026-10-20") \
            + row(slug="kadence", version="1.2.0",
                  latest="1.3.0", updated="2026-11-12")
        themes, findings = audit_text(text, allow_inactive=0)
        summary = wtd.summarize(themes, findings, AS_OF,
                                wtd.parse_version("7.1"))
        table = summary["theme_table"]
        self.assertEqual(table[0]["slug"], "blocksy")
        self.assertEqual(table[0]["risk"], "high")
        self.assertEqual(table[0]["errors"], 2)
        self.assertEqual(table[1]["slug"], "kadence")
        self.assertEqual(table[1]["risk"], "high")
        self.assertEqual(table[2]["slug"], "astra")
        self.assertEqual(table[2]["risk"], "clean")
        self.assertEqual(table[3]["slug"], "astra-child")
        self.assertEqual(table[3]["risk"], "clean")

    def test_medium_label_for_warnings_only(self):
        text = HEADER + BASE_ROWS + row(
            slug="kadence", version="1.2.0", latest="1.3.0")
        themes, findings = audit_text(text)
        summary = wtd.summarize(themes, findings, AS_OF,
                                wtd.parse_version("7.1"))
        table = {item["slug"]: item for item in summary["theme_table"]}
        self.assertEqual(table["kadence"]["risk"], "medium")
        self.assertEqual(table["kadence"]["warnings"], 1)

    def test_duplicate_slugs_share_one_table_row(self):
        text = HEADER + BASE_ROWS + row(slug="oceanwp") \
            + row(name="OceanWP Pro", slug="OceanWP")
        themes, findings = audit_text(text, allow_inactive=0)
        summary = wtd.summarize(themes, findings, AS_OF,
                                wtd.parse_version("7.1"))
        slugs = [item["slug"] for item in summary["theme_table"]]
        self.assertEqual(slugs.count("oceanwp"), 1)
        oceanwp = [item for item in summary["theme_table"]
                   if item["slug"] == "oceanwp"][0]
        self.assertEqual(oceanwp["findings"], 3)


class TestSummarize(unittest.TestCase):
    """Summary counts cover status and rule totals."""

    def test_summary_counts(self):
        themes, findings = audit_text(HEADER + BASE_ROWS)
        summary = wtd.summarize(themes, findings, AS_OF,
                                wtd.parse_version("7.1"))
        self.assertEqual(summary["themes"], 3)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["active"], 1)
        self.assertEqual(summary["inactive"], 2)
        self.assertEqual(summary["parents"], 1)
        self.assertEqual(summary["children"], 1)
        self.assertEqual(summary["fallback_themes"], 1)

    def test_parents_counts_only_installed_parents(self):
        text = HEADER + BASE_ROWS + row(
            slug="blocksy", parent="blocksy-parent")
        themes, findings = audit_text(text)
        summary = wtd.summarize(themes, findings, AS_OF,
                                wtd.parse_version("7.1"))
        self.assertEqual(summary["parents"], 1)
        self.assertEqual(summary["children"], 2)


class TestSampleFiles(unittest.TestCase):
    """The shipped examples produce their documented counts."""

    def test_sort_changes_only_risk_table_order(self):
        args = [SAMPLE_PATH, "--as-of", "2026-12-06", "--json"]
        default = run_cli(args)
        self.assertEqual(default, run_cli(args + ["--sort", "findings"]))
        original = json.loads(default[1])
        rows = original.pop("theme_table")
        self.assertEqual(rows[0]["slug"], "oceanwp")
        for mode, first in (("updated", "storefront"), ("name", "astra")):
            with self.subTest(mode=mode):
                code, out = run_cli(args + ["--sort", mode])
                self.assertEqual(code, 0)
                report = json.loads(out)
                table = report.pop("theme_table")
                self.assertEqual(report, original)
                self.assertCountEqual(table, rows)
                self.assertEqual(table[0]["slug"], first)
                if mode == "updated":
                    keys = [r["last_updated"] or "unknown" for r in table]
                    self.assertIsNone(table[-1]["last_updated"])
                else:
                    keys = [r["theme"].casefold() for r in table]
                self.assertEqual(keys, sorted(keys))

    def test_invalid_sort(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            run_cli([SAMPLE_PATH, "--sort", "invalid"])
        self.assertEqual(exc.exception.code, 2)

    def test_sample_file_counts(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06"])
        self.assertEqual(code, 0)
        self.assertIn(
            "Themes: 31, findings: 51, errors: 39, warnings: 12",
            out)
        self.assertIn(
            "Active: 1, inactive: 30, parents: 1, children: 3, "
            "fallback themes: 2", out)
        self.assertIn(
            "Inactive themes: 27, stale themes: 5, updates "
            "available: 3, missing parents: 1, tested-up-to "
            "lag: 1, requires newer WP: 1, premium no update "
            "source: 3, duplicate slugs: 1, no fallback theme: "
            "0, bad data: 9", out)

    def test_sample_headline_cases(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06"])
        self.assertIn(
            "theme twentytwentyfour is installed but not active",
            out)
        self.assertIn(
            "child theme needs parent theme blocksy-parent", out)
        self.assertIn(
            "theme requires WordPress 7.2, newer than the "
            "installed WordPress 7.1", out)
        self.assertIn(
            "it has customizations recorded, so export them "
            "before deleting", out)

    def test_sample_boundary_rows(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06"])
        self.assertNotIn("sydney: theme last updated", out)
        self.assertIn(
            "customizr: theme last updated 2025-12-05", out)

    def test_sample_check_exits_one(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06",
                             "--check"])
        self.assertEqual(code, 1)

    def test_sample_stale_months_24(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06",
                             "--stale-months", "24"])
        self.assertIn(
            "Themes: 31, findings: 48, errors: 39, warnings: 9",
            out)

    def test_sample_wp_version_72(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06",
                             "--wp-version", "7.2"])
        self.assertIn(
            "Themes: 31, findings: 50, errors: 38, warnings: 12",
            out)
        self.assertNotIn("requires-newer-wp", out)

    def test_sample_allow_inactive_30(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06",
                             "--allow-inactive", "30"])
        self.assertIn(
            "Themes: 31, findings: 24, errors: 12, warnings: 12",
            out)

    def test_sample_woodmart_is_the_allowed_inactive(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06"])
        self.assertNotIn(
            "woodmart: theme woodmart is installed but not active",
            out)
        self.assertIn(
            "woodmart: theme requires WordPress 7.2", out)

    def test_clean_file_passes(self):
        code, out = run_cli([CLEAN_PATH, "--as-of", "2026-12-06"])
        self.assertEqual(code, 0)
        self.assertIn(
            "Themes: 4, findings: 0, errors: 0, warnings: 0", out)
        self.assertIn("All themes clean.", out)

    def test_clean_file_passes_at_default_now(self):
        code, out = run_cli([CLEAN_PATH])
        self.assertIn(
            "Themes: 4, findings: 0, errors: 0, warnings: 0", out)

    def test_warnings_only_file(self):
        code, out = run_cli([WARNINGS_PATH, "--as-of", "2026-12-06",
                             "--check"])
        self.assertEqual(code, 0)
        self.assertIn(
            "Themes: 3, findings: 3, errors: 0, warnings: 3", out)
        code, out = run_cli([WARNINGS_PATH, "--as-of", "2026-12-06",
                             "--check", "--strict"])
        self.assertEqual(code, 1)


class TestCli(unittest.TestCase):
    """CLI flags, exit codes, JSON, stdin, and file output."""

    def test_check_passes_on_clean(self):
        code, out = run_cli([CLEAN_PATH, "--as-of", "2026-12-06",
                             "--check"])
        self.assertEqual(code, 0)

    def test_strict_fails_on_warnings(self):
        code, out = run_cli([WARNINGS_PATH, "--as-of", "2026-12-06",
                             "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_json_output(self):
        code, out = run_cli([SAMPLE_PATH, "--as-of", "2026-12-06",
                             "--json"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["themes"], 31)
        self.assertEqual(report["findings"][0]["rule"],
                         "invalid-version")
        self.assertEqual(len(report["theme_table"]), 30)
        self.assertEqual(report["theme_table"][0]["slug"],
                         "oceanwp")
        self.assertEqual(report["theme_table"][0]["findings"], 4)

    def test_out_writes_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "report.txt")
            code, out = run_cli([CLEAN_PATH, "--as-of", "2026-12-06",
                                 "--out", path])
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(path, encoding="utf-8") as handle:
                self.assertIn("All themes clean.", handle.read())

    def test_stdin_input(self):
        with open(SAMPLE_PATH, encoding="utf-8") as handle:
            text = handle.read()
        buffer = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(text)):
            with redirect_stdout(buffer):
                code = wtd.main(["-", "--as-of", "2026-12-06"])
        self.assertEqual(code, 0)
        self.assertIn("Themes: 31, findings: 51",
                      buffer.getvalue())

    def test_missing_file_exits_two(self):
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            code = wtd.main(["no-such-file.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", buffer.getvalue())

    def test_bad_as_of_exits_two(self):
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            code = wtd.main([CLEAN_PATH, "--as-of", "yesterday"])
        self.assertEqual(code, 2)
        self.assertIn("not a readable date", buffer.getvalue())

    def test_bad_wp_version_exits_two(self):
        with self.assertRaises(SystemExit) as caught:
            wtd.main([CLEAN_PATH, "--wp-version", "banana"])
        self.assertEqual(caught.exception.code, 2)

    def test_stale_window_before_year_one_exits_two(self):
        args = [CLEAN_PATH, "--as-of", "2026-01-01", "--stale-months"]
        self.assertEqual(run_cli(args + ["24300"])[0], 0)
        for months in ("24301", "99999"):
            with self.subTest(months=months):
                error = io.StringIO()
                with redirect_stderr(error):
                    code, out = run_cli(args + [months])
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("--stale-months", error.getvalue())

    def test_negative_stale_months_exits_two(self):
        with self.assertRaises(SystemExit) as caught:
            wtd.main([CLEAN_PATH, "--stale-months", "-1"])
        self.assertEqual(caught.exception.code, 2)

    def test_empty_input_exits_two(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False) as handle:
            handle.write("")
            path = handle.name
        try:
            buffer = io.StringIO()
            with redirect_stderr(buffer):
                code = wtd.main([path])
            self.assertEqual(code, 2)
            self.assertIn("empty", buffer.getvalue())
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
