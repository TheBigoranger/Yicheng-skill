"""Offline preview contracts."""
from pathlib import Path
import unittest

import check


class Delivery(unittest.TestCase):
    def test_selected_plate_only(self):
        out = Path.cwd()
        plate = dict(plate='2',objects=['bracket','bracket'],grams=6.75,seconds=200,layers=5,
                     warnings=['bed_temperature_too_high_than_filament'])
        envelope = dict(min_mm=[0,0,.2],max_mm=[1,1,1],xy_margin_mm=2,z_margin_mm=3)
        data = dict(revision='R2',project=str(out/'part.3mf'),plate='2',segments={'1':1},
                    files={str(out/'plate2-L1.svg'):'sha'},gcode_sha256='g',
                    snapshot=dict(gcode_sha256='g',extrusion=envelope),
                    plates=[dict(plate='1',sliced=False),plate])
        doc = check.handoff(data,out)
        for value in ('bracket','6.75','200',plate['warnings'][0]):
            self.assertIn(value,doc)


if __name__ == '__main__':
    unittest.main()
