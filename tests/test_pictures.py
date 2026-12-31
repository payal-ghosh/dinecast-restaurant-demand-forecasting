"""The thali and pots cope with names from a CSV file and with a week without orders."""
import unittest
import xml.etree.ElementTree as ET

from tests import sys  # noqa: F401  (adds src to the path)
from dinecast.pictures import pots, thali


class PictureTests(unittest.TestCase):
    def test_names_from_a_file_cannot_add_markup(self):
        name = '<script>"x"</script>'
        for picture in (thali([("Thu", 42, True), ("Fri", 0, False)], name), pots([(name, 42)])):
            self.assertNotIn("<script", picture)
            ET.fromstring(picture)

    def test_nothing_to_cook(self):
        for picture in (thali([("Thu", 0, True)], "biryani"), pots([("biryani", 0)]), pots([])):
            ET.fromstring(picture)


if __name__ == "__main__":
    unittest.main()
