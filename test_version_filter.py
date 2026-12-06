# test_version_filter.py
# Check that the version rule selects the correct policy version for each date.

from datetime import date

from version_filter import eligible_chunks, load_chunks


def active_late_fee_ids(on_date):
    # Return the late fee chunk IDs in force on the given date
    chunks = eligible_chunks(load_chunks(), on_date)
    return sorted(c["chunk_id"] for c in chunks if c["document"] == "Late Fee Policy")


def test_no_late_fee_version_before_effective_date():
    # Before version 1 takes effect, no late fee clause is in force
    assert active_late_fee_ids(date(2026, 11, 29)) == []


def test_version_1_in_force_in_december():
    # Version 1 is in force from 1 December 2026 until version 2 takes effect
    assert active_late_fee_ids(date(2026, 12, 15)) == [
        "late_fee_policy_v1-clause-1",
        "late_fee_policy_v1-clause-2",
        "late_fee_policy_v1-clause-3",
    ]


def test_version_2_replaces_version_1():
    # Version 2 is in force from 1 February 2027 and version 1 is no longer used
    assert active_late_fee_ids(date(2027, 2, 10)) == [
        "late_fee_policy_v2-clause-1",
        "late_fee_policy_v2-clause-2",
        "late_fee_policy_v2-clause-3",
    ]