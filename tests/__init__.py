"""Test package.

CI diagnostics: emit GitHub Actions error annotations for failures so
the failing test is visible via the check-runs annotations API even
when job logs are not accessible. No effect on test outcomes.
"""
import os
import unittest

if os.environ.get("GITHUB_ACTIONS") == "true":
    _orig_failure = unittest.TestResult.addFailure
    _orig_error = unittest.TestResult.addError

    def _annotate(kind, test, err):
        try:
            detail = unittest.TestResult()._exc_info_to_string(err, test)
            msg = detail.replace("%", "%25").replace("\r", "%0D") \
                        .replace("\n", "%0A")[:1500]
            print(f"::error title={kind}: {test.id()}::{msg}", flush=True)
        except Exception:
            pass

    def _add_failure(self, test, err):
        _annotate("FAIL", test, err)
        return _orig_failure(self, test, err)

    def _add_error(self, test, err):
        _annotate("ERROR", test, err)
        return _orig_error(self, test, err)

    unittest.TestResult.addFailure = _add_failure
    unittest.TestResult.addError = _add_error
