import unittest

from scripts.smoke_test import validate_response


class SmokeValidationTestCase(unittest.TestCase):
    def test_accepts_expected_home_response(self):
        validate_response(200, 'text/html; charset=utf-8',
                          b'<h1>Hello, Stranger!</h1>')

    def test_rejects_false_success_with_http_200(self):
        with self.assertRaises(AssertionError):
            validate_response(200, 'application/json', b'{"message":"wrong page"}')
