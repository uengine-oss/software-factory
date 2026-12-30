"""(textio) 다른 쪽이 읽는 동안의 파일 바꾸기 — Windows 에서만 os.replace 에 끼우지만, 되풀이하는 규칙은 어디서나 같다."""
import os
import unittest

import helpers  # noqa: F401 — collector 폴더를 찾게
from changeboard import textio


class PatientReplaceTest(unittest.TestCase):
    def fake(self, fails):
        self.n = 0

        def replace(src, dst):
            self.n += 1
            if self.n <= fails:
                raise PermissionError(13, "읽는 중")
            return (src, dst)
        return replace

    def test_waits_until_the_reader_is_done(self):
        self.assertEqual(textio.patient(self.fake(3), step=0.001)("a", "b"), ("a", "b"))
        self.assertEqual(self.n, 4)

    def test_gives_up_with_the_same_error(self):
        with self.assertRaises(PermissionError):
            textio.patient(self.fake(10 ** 9), wait=0.02, step=0.001)("a", "b")

    def test_other_errors_are_not_retried(self):
        def gone(src, dst):
            self.n += 1
            raise FileNotFoundError(2, "없음")
        self.n = 0
        with self.assertRaises(FileNotFoundError):
            textio.patient(gone)("a", "b")
        self.assertEqual(self.n, 1)

    @unittest.skipIf(os.name == "nt", "Windows 는 끼운다")
    def test_untouched_elsewhere(self):
        before = os.replace
        textio.patient_replace()
        self.assertIs(os.replace, before)


if __name__ == "__main__":
    unittest.main()
