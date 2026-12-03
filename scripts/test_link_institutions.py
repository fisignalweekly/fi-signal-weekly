#!/usr/bin/env python3
"""Tests for scripts/link_institutions.py. Run: python3 scripts/test_link_institutions.py"""

from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import link_institutions as li  # noqa: E402


def bank(fid, name, state, website="", assets=1000, also="", hc=""):
    return {
        "id": fid,
        "name": name,
        "charter_type": "bank",
        "state": state,
        "website": website,
        "total_assets": assets,
        "assets_as_of": "2026Q2",
        "assets_report_date": "2026-06-30",
        "holding_company": hc,
        "also_known_as": also,
    }


def cu(fid, name, state, website="", assets=1000, also=""):
    return {
        "id": fid,
        "name": name,
        "charter_type": "cu",
        "state": state,
        "website": website,
        "total_assets": assets,
        "assets_as_of": "2026Q2",
        "assets_report_date": "2026-06-30",
        "holding_company": "",
        "also_known_as": also,
    }


def row(institution, state, source_url, rid="t-test", note=""):
    return {
        "id": rid,
        "institution": institution,
        "state": state,
        "source_url": source_url,
        "assets_note": note,
    }


def link(institutions, trigger, ovr=None):
    inst = {r["id"]: r for r in institutions}
    return li.match(trigger, inst, li.build_index(inst), ovr or {})


class OutOfStateWebsiteRule(unittest.TestCase):
    """t382-style: a unique out-of-state name must not beat a same-state FDIC website."""

    def test_unique_out_of_state_yields_to_same_state_website(self):
        # Names collide after spaces are stripped (River First vs RiverFirst).
        # The same-state bank's FDIC name does not match the row, but its website does.
        rec, how = link(
            [
                bank("fdic-10001", "RiverFirst Bank", "IL", "www.riverfirstbank.com"),
                bank("fdic-10002", "Rivers Bank of the Valley", "TN", "www.RFB.bank"),
            ],
            row("River First Bank", "TN", "https://rfb.bank/new-online-banking/"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-10002")
        self.assertEqual(how, "website_state")

    def test_unique_out_of_state_kept_when_no_same_state_website(self):
        rec, how = link(
            [
                bank("fdic-10001", "RiverFirst Bank", "IL", "www.riverfirstbank.com"),
                bank("fdic-10002", "Rivers Bank of the Valley", "TN", "www.valleybank.example"),
            ],
            row("River First Bank", "TN", "https://rfb.bank/new-online-banking/"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-10001")
        self.assertEqual(how, "name_unique_out_of_state")

    def test_compound_state_name_match_not_replaced_by_other_same_state_website(self):
        # Compound row state "WI / WI" lists WI, so the first-named unique match
        # is in-state (name_state). A different same-state bank may own the
        # source domain (the second-named FI). Keep the first-named match; do
        # not retarget onto the source domain.
        rec, how = link(
            [
                bank("fdic-20001", "North Ridge Bank, N.A.", "WI", "www.northridge.example"),
                bank("fdic-20002", "Lakeside State Bank", "WI", "www.lakeside.example"),
            ],
            row(
                "North Ridge Bank / Lakeside State Bank",
                "WI / WI",
                "https://www.lakeside.example/merger",
            ),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-20001")
        self.assertEqual(how, "name_state")

    def test_ambiguous_same_state_websites_block_out_of_state_match(self):
        rec, how = link(
            [
                bank("fdic-10001", "RiverFirst Bank", "IL", "www.riverfirstbank.com"),
                bank("fdic-10002", "Rivers Bank of the Valley", "TN", "www.RFB.bank"),
                bank("fdic-10003", "Ridge Bank", "TN", "rfb.bank"),
            ],
            row("River First Bank", "TN", "https://rfb.bank/new-online-banking/"),
        )
        self.assertIsNone(rec)
        self.assertEqual(how, "unmatched")

    def test_same_state_credit_union_website_is_not_used(self):
        rec, how = link(
            [
                bank("fdic-10001", "RiverFirst Bank", "IL", "www.riverfirstbank.com"),
                cu("ncua-10002", "River First", "TN", "www.rfb.bank"),
            ],
            row("River First Bank", "TN", "https://rfb.bank/new-online-banking/"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-10001")
        self.assertEqual(how, "name_unique_out_of_state")

    def test_in_state_name_still_wins_over_website(self):
        rec, how = link(
            [
                bank("fdic-10001", "River First Bank", "TN", "www.other.example"),
                bank("fdic-10002", "Rivers Bank of the Valley", "TN", "www.RFB.bank"),
            ],
            row("River First Bank", "TN", "https://rfb.bank/new-online-banking/"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-10001")
        self.assertEqual(how, "name_state")


class CompoundRowStates(unittest.TestCase):
    """Rows whose state field lists more than one code, e.g. 'WI / WI' or 'ND / TX'."""

    def test_row_states_splits_and_dedupes(self):
        self.assertEqual(li.row_states({"state": "WI / WI"}), {"WI"})
        self.assertEqual(li.row_states({"state": "ND / TX"}), {"ND", "TX"})
        self.assertEqual(li.row_states({"state": "NE / CO / NM"}), {"NE", "CO", "NM"})
        self.assertEqual(li.row_states({"state": "MO"}), {"MO"})
        self.assertEqual(li.row_states({"state": ""}), set())
        self.assertEqual(li.row_states({}), set())

    def test_repeated_compound_state_is_in_state(self):
        rec, how = link(
            [bank("fdic-30001", "North Ridge Bank, N.A.", "WI")],
            row("North Ridge Bank / Lakeside State Bank", "WI / WI", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30001")
        self.assertEqual(how, "name_state")

    def test_two_listed_states_match_first(self):
        rec, how = link(
            [bank("fdic-30002", "Prairie Trust Bank", "ND")],
            row("Prairie Trust Bank / Dominion Bank", "ND / TX", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30002")
        self.assertEqual(how, "name_state")

    def test_two_listed_states_match_second_code(self):
        rec, how = link(
            [bank("fdic-30003", "Prairie Trust Bank", "TX")],
            row("Prairie Trust Bank / Dominion Bank", "ND / TX", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30003")
        self.assertEqual(how, "name_state")

    def test_second_segment_in_listed_state(self):
        rec, how = link(
            [cu("ncua-40001", "Smart Financial", "TX")],
            row("TDECU / Smart Financial Credit Union", "TX / TX", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "ncua-40001")
        self.assertEqual(how, "name_state_segment2")

    def test_first_named_in_listed_state_wins_over_later_segment(self):
        # Two CUs share a short trade name nationwide, so the first name is not
        # unique. The first-named CU is in one of the row's listed states and
        # must win over a later-named unique CU in the other listed state.
        rec, how = link(
            [
                cu("ncua-40002", "SAFE", "CA"),
                cu("ncua-40003", "SAFE", "SC"),
                cu("ncua-40004", "Boeing Employees", "WA", also="BECU"),
            ],
            row("SAFE Credit Union / BECU", "CA / WA", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "ncua-40002")
        self.assertEqual(how, "name_state")

    def test_compound_still_true_out_of_state_when_unique(self):
        rec, how = link(
            [bank("fdic-30004", "RiverFirst Bank", "IL", "www.riverfirstbank.com")],
            row("River First Bank", "CA / WA", "https://rfb.bank/news"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30004")
        self.assertEqual(how, "name_unique_out_of_state")

    def test_compound_true_out_of_state_yields_to_same_state_website(self):
        rec, how = link(
            [
                bank("fdic-30004", "RiverFirst Bank", "IL", "www.riverfirstbank.com"),
                bank("fdic-30005", "Rivers Bank of the Valley", "CA", "www.RFB.bank"),
            ],
            row("River First Bank", "CA / WA", "https://rfb.bank/news"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30005")
        self.assertEqual(how, "website_state")

    def test_holding_company_in_listed_state(self):
        rec, how = link(
            [bank("fdic-30006", "Valley National Bank", "NJ", assets=2000, hc="Valley National Bancorp")],
            row("Valley National Bancorp (Valley Bank) / Other Bancorp", "NJ / IL", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30006")
        self.assertEqual(how, "holding_company")

    def test_holding_company_still_out_of_state_when_not_listed(self):
        rec, how = link(
            [bank("fdic-30007", "Valley National Bank", "KS", assets=2000, hc="Valley National Bancorp")],
            row("Valley National Bancorp (Valley Bank) / Other Bancorp", "NJ / IL", "https://example.com/merger"),
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["id"], "fdic-30007")
        self.assertEqual(how, "holding_company_out_of_state")

    def test_ambiguous_same_name_in_two_listed_states_is_unmatched(self):
        rec, how = link(
            [
                bank("fdic-30008", "Prairie Trust Bank", "ND"),
                bank("fdic-30009", "Prairie Trust Bank", "TX"),
            ],
            row("Prairie Trust Bank", "ND / TX", "https://example.com/news"),
        )
        self.assertIsNone(rec)
        self.assertEqual(how, "unmatched")





class FiNameOverride(unittest.TestCase):
    """Optional fi_name column on institution_overrides.csv (last, backward-compatible)."""

    def setUp(self):
        import tempfile
        self._tmp = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _write(self, content, name="overrides.csv"):
        path = os.path.join(self._tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_three_column_file_has_no_names(self):
        path = self._write(
            "trigger_id,fi_id,note\n"
            "t382,fdic-34517,People First Bank is CERT 34517\n"
        )
        ovr, names = li.load_overrides(path)
        self.assertEqual(ovr, {"t382": "fdic-34517"})
        self.assertEqual(names, {})

    def test_optional_fi_name_column_read_only_when_set(self):
        path = self._write(
            "trigger_id,fi_id,note,fi_name\n"
            "t004,ncua-23279,no display name,\n"
            't382,fdic-34517,renamed,"People First Bank (formerly Peoples Bank of East Tennessee)"\n'
        )
        ovr, names = li.load_overrides(path)
        self.assertEqual(ovr["t004"], "ncua-23279")
        self.assertEqual(ovr["t382"], "fdic-34517")
        self.assertNotIn("t004", names)
        self.assertEqual(
            names["t382"],
            "People First Bank (formerly Peoples Bank of East Tennessee)",
        )

    def test_rows_without_fourth_field_still_parse(self):
        path = self._write(
            "trigger_id,fi_id,note,fi_name\n"
            "t004,ncua-23279,short note\n"
            "t382,fdic-34517,renamed,People First Bank (formerly Peoples Bank of East Tennessee)\n"
        )
        ovr, names = li.load_overrides(path)
        self.assertEqual(ovr["t004"], "ncua-23279")
        self.assertNotIn("t004", names)
        self.assertEqual(
            names["t382"],
            "People First Bank (formerly Peoples Bank of East Tennessee)",
        )

    def test_linked_fields_uses_override_name(self):
        rec = bank("fdic-34517", "Peoples Bank of East Tennessee", "TN")
        fields = li.linked_fields(
            rec,
            "override",
            "t382",
            {"t382": "People First Bank (formerly Peoples Bank of East Tennessee)"},
        )
        self.assertEqual(fields["fi_id"], "fdic-34517")
        self.assertEqual(
            fields["fi_name"],
            "People First Bank (formerly Peoples Bank of East Tennessee)",
        )
        self.assertEqual(fields["fi_match"], "override")
        # The institution record itself is not renamed.
        self.assertEqual(rec["name"], "Peoples Bank of East Tennessee")

    def test_linked_fields_falls_back_to_record_name(self):
        rec = bank("fdic-34517", "Peoples Bank of East Tennessee", "TN")
        self.assertEqual(li.linked_fields(rec, "override", "t382", {})["fi_name"],
                         "Peoples Bank of East Tennessee")
        self.assertEqual(li.linked_fields(rec, "name_state", "t001", {"t382": "Other"})["fi_name"],
                         "Peoples Bank of East Tennessee")
        self.assertEqual(li.display_name(rec, "t382", None), "Peoples Bank of East Tennessee")



if __name__ == "__main__":
    unittest.main(verbosity=2)
