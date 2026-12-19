import os
import unittest

import helpers  # noqa: F401
import launchd


class LaunchdTest(unittest.TestCase):
    def test_plist_shape(self):
        d = launchd.plist_dict()
        self.assertEqual(d["Label"], launchd.config.LABEL)
        self.assertTrue(d["Label"])
        self.assertEqual(d["EnvironmentVariables"]["CHANGEBOARD_LABEL"], d["Label"])
        self.assertFalse([k for k in d["EnvironmentVariables"] if "TOKEN" in k or "SECRET" in k])
        self.assertEqual(d["StartInterval"], 60)
        self.assertTrue(d["ProgramArguments"][-1].endswith(os.path.join("collector", "collect.py")))
        self.assertTrue(os.path.exists(d["ProgramArguments"][-1]))
        self.assertIn("/opt/homebrew/bin", d["EnvironmentVariables"]["PATH"])  # gh


if __name__ == "__main__":
    unittest.main()
