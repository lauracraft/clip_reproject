import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from validation import validate


class ValidationTests(unittest.TestCase):
    def test_parameters(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input"
            source.mkdir()
            output = root / "output"
            output.mkdir()
            (source / "roads.shp").touch()
            admin = root / "admin.shp"
            admin.touch()
            params = SimpleNamespace(
                osm_dir=str(source),
                admin_path=str(admin),
                field_name="name",
                attr_value="City",
                epsg="4326",
                result_dir=str(output),
            )
            validate(params)
            for field, value in [
                ("epsg", "abc"),
                ("field_name", ""),
                ("result_dir", str(source)),
            ]:
                with self.subTest(field=field):
                    invalid = SimpleNamespace(**vars(params))
                    setattr(invalid, field, value)
                    with self.assertRaises(ValueError):
                        validate(invalid)
