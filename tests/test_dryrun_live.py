import pytest

import dryrun_live


def test_check_some_run_appended_raises_when_every_run_was_a_no_op():
    """A2: if every stand-in window is older than the table's watermark, every
    run takes the NO-OP branch, `check()` passes trivially, and the script
    would print ALL DRY RUNS PASSED having never exercised an append. The
    rehearsal must fail loudly instead.
    """
    with pytest.raises(SystemExit, match="no run appended anything"):
        dryrun_live.check_some_run_appended(0)


def test_check_some_run_appended_passes_when_at_least_one_run_appended():
    dryrun_live.check_some_run_appended(1)
    dryrun_live.check_some_run_appended(3)
