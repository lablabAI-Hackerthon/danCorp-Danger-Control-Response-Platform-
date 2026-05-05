import unittest
from dangcorp.utils import sanitize_log_input

class TestLogSanitization(unittest.TestCase):
    def test_sanitize_log_input(self):
        # Basic replacement
        self.assertEqual(sanitize_log_input("hello\nworld"), "hello world")
        self.assertEqual(sanitize_log_input("hello\rworld"), "hello world")

        # CRLF combination
        self.assertEqual(sanitize_log_input("hello\r\nworld"), "hello  world")

        # Multiple instances
        self.assertEqual(sanitize_log_input("line1\nline2\rline3\r\nline4"), "line1 line2 line3  line4")

        # Non-string input should be returned as-is
        self.assertEqual(sanitize_log_input(123), 123)
        self.assertEqual(sanitize_log_input(None), None)
        self.assertEqual(sanitize_log_input({"key": "value"}), {"key": "value"})

if __name__ == '__main__':
    unittest.main()
