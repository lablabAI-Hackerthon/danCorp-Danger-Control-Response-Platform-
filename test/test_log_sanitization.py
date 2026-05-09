import unittest
from dangcorp.utils import sanitize_log_input

class TestLogSanitization(unittest.TestCase):
    def test_sanitize_log_input(self):
        self.assertEqual(sanitize_log_input("test\nstring"), "test string")
        self.assertEqual(sanitize_log_input("test\rstring"), "test string")
        self.assertEqual(sanitize_log_input("test\r\nstring"), "test  string")
        self.assertEqual(sanitize_log_input(None), "")
        self.assertEqual(sanitize_log_input(123), "123")
        self.assertEqual(sanitize_log_input("clean string"), "clean string")

if __name__ == '__main__':
    unittest.main()
