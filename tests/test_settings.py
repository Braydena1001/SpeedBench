import unittest

from app.core.settings import get_bool_setting


class Settings:

    def __init__(self, value):
        self._value = value

    def value(self, key, default):
        return self._value


class BooleanSettingTests(unittest.TestCase):

    def test_reads_string_values_without_treating_false_as_true(self):
        self.assertFalse(get_bool_setting(Settings("false"), "enabled"))
        self.assertTrue(get_bool_setting(Settings("true"), "enabled"))

    def test_reads_native_values_and_uses_default_for_invalid_strings(self):
        self.assertFalse(get_bool_setting(Settings(False), "enabled"))
        self.assertTrue(get_bool_setting(Settings(1), "enabled"))
        self.assertTrue(
            get_bool_setting(Settings("invalid"), "enabled", True)
        )


if __name__ == "__main__":
    unittest.main()
