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
        # Compound row state "WI / WI" is not equal to "WI", so the matcher labels a
        # unique in-listed-state name as name_unique_out_of_state. A different
        # same-state bank may own the source domain (the second-named FI). Keep
        # the first-named unique match; do not retarget onto the source domain.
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
        self.assertEqual(how, "name_unique_out_of_state")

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
