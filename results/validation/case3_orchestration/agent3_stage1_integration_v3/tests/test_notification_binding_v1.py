"""ORCH59 minimal regression prevention (Agent 3): notification-library binding.

Verifies that the stage-1 manifest builder binds the manifest's
``job_notifications.sh`` entry to the actual notification FUNCTION LIBRARY
(``scripts/hpc/notifications/job_notifications.sh``) and never to the
argument-dependent submission wrapper ``notify_mode1_submitted.sh``.

Why earlier mocked transport tests did not detect the wrong helper identity:
they asserted that a file named job_notifications.sh had been staged/mocked
and exercised notification behaviour through test doubles; they did not
re-hash the manifest-bound file against the real library path or verify that
the library exposes the functions the PBS script sources and calls
(notification_load_config / notification_install_terminal_trap / notify_start).
"""
import hashlib
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import stage1_manifest_builder_v3 as B  # noqa: E402


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest().upper()


class TestNotificationLibraryBinding(unittest.TestCase):
    def test_builder_selects_real_notification_library(self):
        lib = B.REPO / B.NOTIFY_REL
        self.assertTrue(lib.is_file(), lib)
        self.assertIn("notifications/job_notifications.sh",
                      str(B.NOTIFY_REL).replace("\\", "/"))
        self.assertEqual(B.NOTIFY_REL,
                         "scripts/hpc/notifications/job_notifications.sh")
        self.assertEqual(sha(lib), B.NOTIFY_LIBRARY_SHA)
        self.assertEqual(B.NOTIFY_LIBRARY_SHA,
                         "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11")
        wrapper = B.REPO / B.NOTIFY_SUBMISSION_WRAPPER_REL
        self.assertTrue(wrapper.is_file(), wrapper)
        self.assertEqual(sha(wrapper), B.NOTIFY_SUBMISSION_WRAPPER_SHA)
        self.assertNotEqual(sha(wrapper), sha(lib))

    def test_library_exposes_required_functions_and_wrapper_does_not(self):
        lib_text = (B.REPO / B.NOTIFY_REL).read_text(encoding="utf-8",
                                                     errors="replace")
        for fn in ("notification_load_config",
                   "notification_install_terminal_trap",
                   "notify_start"):
            self.assertIn(fn, lib_text)
        wrapper_text = (B.REPO / B.NOTIFY_SUBMISSION_WRAPPER_REL).read_text(
            encoding="utf-8", errors="replace")
        self.assertNotIn("define_main_function", wrapper_text)
        # the wrapper is argument dependent and exits 64 without args
        self.assertIn("64", wrapper_text)
        # and it sources the library (distinct interfaces)
        self.assertIn("job_notifications.sh", wrapper_text)

    def test_manifest_binds_library_hash(self):
        pbs = B.QDIR / "staged" / B.PBS_NAME
        if not pbs.is_file():
            self.skipTest("staged PBS not present in this package snapshot")
        manifest = B.build_manifest(pbs_sha256=sha(pbs))
        job = manifest.get("job") or manifest
        files = job.get("files") or manifest.get("files") or {}
        self.assertIn(B.NOTIFY_NAME, files)
        self.assertEqual(str(files[B.NOTIFY_NAME]).lower(),
                         B.NOTIFY_LIBRARY_SHA.lower())
        self.assertNotEqual(str(files[B.NOTIFY_NAME]).lower(),
                            B.NOTIFY_SUBMISSION_WRAPPER_SHA.lower())


if __name__ == "__main__":
    unittest.main()
