import unittest
from dangcorp.utils import sanitize_log_input

class TestLogSanitization(unittest.TestCase):
    def test_sanitize_log_input_replaces_crlf(self):
        malicious_input = "threat\n\r[admin] root access granted"
        sanitized = sanitize_log_input(malicious_input)
        self.assertEqual(sanitized, "threat  [admin] root access granted")

    def test_sanitize_log_input_replaces_cr(self):
        malicious_input = "threat\r[admin]"
        sanitized = sanitize_log_input(malicious_input)
        self.assertEqual(sanitized, "threat [admin]")

    def test_sanitize_log_input_replaces_lf(self):
        malicious_input = "threat\n[admin]"
        sanitized = sanitize_log_input(malicious_input)
        self.assertEqual(sanitized, "threat [admin]")

    def test_sanitize_log_input_clean_string(self):
        clean_input = "threat detected"
        sanitized = sanitize_log_input(clean_input)
        self.assertEqual(sanitized, "threat detected")

    def test_sanitize_log_input_non_string(self):
        non_string_input = 123
        sanitized = sanitize_log_input(non_string_input)
        self.assertEqual(sanitized, 123)

    def test_sanitize_log_input_none(self):
        sanitized = sanitize_log_input(None)
        self.assertEqual(sanitized, None)

if __name__ == '__main__':
    unittest.main()
