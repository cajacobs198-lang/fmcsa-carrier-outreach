"""All names, companies and numbers here are made up."""
import unittest
from datetime import date
from unittest import mock

import contacts as c
import fmcsa


def row(**changes):
    base = dict(dot_number="1", legal_name="EXAMPLE FREIGHT LLC", company_officer_1="PAT EXAMPLE",
                email_address="Pat@Example.com", phone="5555550100", truck_units="12",
                owntrail="8", trmtrail="2", classdef="AUTHORIZED FOR HIRE", crgo_coldfood="X",
                phy_city="MIAMI", phy_state="FL", mcs150_date="20261101")
    return {**base, **changes}


class Names(unittest.TestCase):
    def test_plain_name(self):
        self.assertEqual(c.parse_name("PAT Q SAMPLE"), ("Pat Q Sample", "Pat", "Sample", []))

    def test_suffix_is_not_the_surname(self):
        self.assertEqual(c.parse_name("PAT SAMPLE, JR.")[1:], ("Pat", "Sample", []))
        self.assertEqual(c.parse_name("PAT SAMPLE III")[0], "Pat Sample III")

    def test_title_is_dropped(self):
        self.assertEqual(c.parse_name("PAT SAMPLE, VICE PRESIDENT"), ("Pat Sample", "Pat", "Sample", []))

    def test_things_that_are_not_people_are_flagged(self):
        for raw in ("SAMPLE TRUCKING, INC.", "PAT@SAMPLE.COM", "PAT &LEE SAMPLE", "SAMPLE, PAT", "PAT",
                    "NO NAME GIVEN PAT"):
            self.assertIn("check name", c.parse_name(raw)[3], raw)

    def test_missing_name(self):
        self.assertEqual(c.parse_name(None)[3], ["no officer name"])


class LikelyOwner(unittest.TestCase):
    def test_surname_must_be_a_whole_word(self):
        self.assertTrue(c.is_likely_owner("Sample", "SAMPLE BROS INC"))
        self.assertTrue(c.is_likely_owner("Sample", "", "SAMPLE'S HAULING"))
        self.assertFalse(c.is_likely_owner("Rand", "GRAND FREIGHT LLC"))

    def test_very_short_surnames_do_not_match(self):
        self.assertFalse(c.is_likely_owner("Li", "LI FREIGHT"))


class ContactDetails(unittest.TestCase):
    def test_phone(self):
        self.assertEqual(c.format_phone("15555550100"), "(555) 555-0100")
        self.assertEqual(c.format_phone("0000000000"), "")
        self.assertEqual(c.format_phone("555010"), "")

    def test_email(self):
        self.assertEqual(c.check_email(" A@Gmail.com", {}), ("a@gmail.com", "personal", []))
        self.assertEqual(c.check_email("not an email", {})[2], ["bad email"])
        self.assertIn("may be an agent", c.check_email("a@b.com", {"a@b.com": 40})[2][0])

    def test_formula_text_is_neutralized(self):
        self.assertEqual(c.safe_cell("=HYPERLINK(1)"), "'=HYPERLINK(1)")
        self.assertEqual(c.safe_cell(12), 12)


class Contacts(unittest.TestCase):
    def test_row_to_contact(self):
        got = c.to_contact(row())
        self.assertEqual((got["likely_owner"], got["trailers"], got["for_hire"], got["review"]), ("Y", 10, "Y", ""))

    def test_new_carrier_without_an_update_date(self):
        self.assertEqual(c.to_contact(row(mcs150_date=None, add_date="20261215"))["record_updated"], "2026-12-15")

    def test_a_flagged_name_is_never_a_likely_owner(self):
        self.assertEqual(c.to_contact(row(company_officer_1="EXAMPLE FREIGHT, INC"))["likely_owner"], "")

    def test_same_person_with_two_dot_numbers_is_merged(self):
        got = c.merge_duplicates([c.to_contact(row()), c.to_contact(row(dot_number="2", truck_units="18"))])
        self.assertEqual([(g["dot_number"], g["other_dot_numbers"]) for g in got], [("2", "1")])

    def test_different_people_sharing_an_email_are_kept(self):
        rows = [row(), row(dot_number="2", company_officer_1="LEE SAMPLE")]
        self.assertEqual(len(c.merge_duplicates(map(c.to_contact, rows))), 2)

    def test_rows_that_need_review_go_last(self):
        got = c.rank([c.to_contact(row(email_address="")), c.to_contact(row(dot_number="2"))])
        self.assertEqual([g["dot_number"] for g in got], ["2", "1"])


class Query(unittest.TestCase):
    def test_filter(self):
        where = fmcsa.build_where("produce", 10, 20, state="fl", added_within_days=30, today=date(2026, 12, 21))
        for part in ("crgo_produce='X'", "carrier_operation='A'", "phy_state='FL'",
                     "add_date >= '20261121'",
                     "(mcs150_date >= '20241221' OR add_date >= '20241221')"):
            self.assertIn(part, where)

    def test_state_is_validated(self):
        with self.assertRaises(ValueError):
            fmcsa.build_where("produce", 1, 2, state="F'")

    def test_missing_rows_raise_an_error(self):
        with mock.patch.object(fmcsa, "query", side_effect=[[{"n": "2"}], [{"dot_number": "1"}], []]):
            with self.assertRaises(RuntimeError):
                fmcsa.fetch_carriers("x")


if __name__ == "__main__":
    unittest.main()
