"""Проверки путей, EPSG и доступа к результатам без QGIS."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from validation import check_output, validate


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.osm = self.root / "osm"
        self.osm.mkdir()
        (self.osm / "roads.shp").touch()
        self.admin = self.root / "admin.shp"
        self.admin.touch()
        self.result = self.root / "result"
        self.params = SimpleNamespace(
            osm_dir=str(self.osm),
            admin_path=str(self.admin),
            field_name="ref",
            attr_value="TEST",
            epsg="20914",
            result_dir=str(self.result),
            show_results=False,
        )

    def test_valid(self):
        validate(self.params)

    def test_blank_attribute(self):
        self.params.attr_value = " "
        with self.assertRaises(ValueError):
            validate(self.params)

    def test_missing_folder(self):
        self.params.osm_dir = str(self.root / "missing")
        with self.assertRaises(ValueError):
            validate(self.params)

    def test_empty_folder(self):
        (self.osm / "roads.shp").unlink()
        with self.assertRaises(ValueError):
            validate(self.params)

    def test_missing_admin(self):
        self.admin.unlink()
        with self.assertRaises(ValueError):
            validate(self.params)

    def test_bad_epsg(self):
        for value in ("EPSG:4326", "0", "-1", "12.5", "9999999999999999"):
            with self.subTest(value=value):
                self.params.epsg = value
                with self.assertRaises(ValueError):
                    validate(self.params)

    def test_same_directory(self):
        self.params.result_dir = str(self.osm)
        with self.assertRaises(ValueError):
            validate(self.params)

    def test_output_is_file(self):
        self.result.touch()
        with self.assertRaises(ValueError):
            validate(self.params)

    def test_output_creation(self):
        check_output(self.result)
        self.assertFalse(self.result.exists())
        check_output(self.result, create=True)
        self.assertTrue(self.result.is_dir())
        self.assertEqual(list(self.result.iterdir()), [])

    def test_output_below_file(self):
        self.result.touch()
        with self.assertRaises(ValueError):
            check_output(self.result / "child")


if __name__ == "__main__":
    unittest.main()
