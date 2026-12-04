#  Created by Martin Strohalm, Thermo Fisher Scientific

import sqlite3
import unittest
from contextlib import closing
import pyeds


class TestCase(unittest.TestCase):
    """Test case for flags queries."""
    
    
    def setUp(self):
        """Prepare test case data."""
        
        self.result_file = r"./data.cdResult"
    
    
    def test_contains(self):
        """Tests whether flags queries require all mask bits."""
        
        self.assertEqual(self._read_flags("Flags = 2"), [2])
        self.assertEqual(self._read_flags("Flags CONTAINS 2"), [2, 3, 6, 7])
        self.assertEqual(self._read_flags("Flags CONTAINS 6"), [6, 7])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS 2"), [0, 1])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS 6"), [0, 1, 2, 3])
    
    
    def test_contains_zero(self):
        """Tests whether a zero mask matches only zero."""
        
        self.assertEqual(self._read_flags("Flags CONTAINS 0"), [0])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS 0"), [1, 2, 3, 6, 7])
        self.assertEqual(self._read_flags("Flags CONTAINS 9223372036854775807"), [])
        self.assertEqual(self._read_flags("Flags CONTAINS -9223372036854775808"), [])
    
    
    def test_contains_high_bits(self):
        """Tests whether flags queries match high bits."""
        
        high_bit = 1 << 40
        combined = high_bit | 2
        maximum = (1 << 63) - 1
        flags = (None, 0, 2, high_bit, combined, maximum)
        
        # check a high bit
        self.assertEqual(self._read_flags("Flags CONTAINS %d" % high_bit, flags=flags), [high_bit, combined, maximum])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS %d" % high_bit, flags=flags), [0, 2])
        
        # check a combined mask
        self.assertEqual(self._read_flags("Flags CONTAINS %d" % combined, flags=flags), [combined, maximum])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS %d" % combined, flags=flags), [0, 2, high_bit])
        
        # check the maximum mask
        self.assertEqual(self._read_flags("Flags CONTAINS %d" % maximum, flags=flags), [maximum])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS %d" % maximum, flags=flags), [0, 2, high_bit, combined])
    
    
    def test_contains_negative(self):
        """Tests whether flags queries match negative values and masks."""
        
        minimum = -(1 << 63)
        combined = minimum | 2
        flags = (None, minimum, combined, -2, -1, 0, 1, 2)
        
        # check the sign bit
        self.assertEqual(self._read_flags("Flags CONTAINS %d" % minimum, flags=flags), [minimum, combined, -2, -1])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS %d" % minimum, flags=flags), [0, 1, 2])
        
        # check a combined mask
        self.assertEqual(self._read_flags("Flags CONTAINS %d" % combined, flags=flags), [combined, -2, -1])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS %d" % combined, flags=flags), [minimum, 0, 1, 2])
        
        # check all bits
        self.assertEqual(self._read_flags("Flags CONTAINS -1", flags=flags), [-1])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS -1", flags=flags), [minimum, combined, -2, 0, 1, 2])
        
        # check a positive mask against negative values
        self.assertEqual(self._read_flags("Flags CONTAINS 2", flags=flags), [combined, -2, -1, 2])
        self.assertEqual(self._read_flags("Flags NOT CONTAINS 2", flags=flags), [minimum, 0, 1])
    
    
    def test_contains_composed(self):
        """Tests whether flags queries support names, logic and paging."""
        
        # check display names and mixed parameter types
        names = {"Hit Type": "[Flags]", "Flags": "[Flags]"}
        query = "'Hit Type' CONTAINS 2 AND Flags != 3 ORDER BY Flags DESC LIMIT 2"
        self.assertEqual(self._read_flags(query, names), [7, 6])
        
        # check grouping and explicit NULL selection
        query = "(Flags CONTAINS 2 AND Flags != 3) OR Flags IS NULL"
        self.assertEqual(self._read_flags(query), [None, 2, 6, 7])
    
    
    def test_contains_invalid_masks(self):
        """Tests whether flag masks must be signed 64-bit integers."""
        
        with self.assertRaises(ValueError):
            pyeds.eds.EDSQuery("Flags CONTAINS 1.5").parse()
        
        with self.assertRaises(ValueError):
            pyeds.eds.EDSQuery("Flags NOT CONTAINS 'flag'").parse()
        
        with self.assertRaises(ValueError):
            pyeds.eds.EDSQuery("Flags CONTAINS 9223372036854775808").parse()
        
        with self.assertRaises(ValueError):
            pyeds.eds.EDSQuery("Flags CONTAINS -9223372036854775809").parse()
    
    
    def test_read_flags(self):
        """Tests whether Read and Count support flags queries."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get expected IDs using the enum API
            values = list(eds.Read("BestHitIonInstanceItem", properties=["BestHitType"]))
            expected = [item.IDs for item in values if item.BestHitType is not None and item.BestHitType.Contains(2)]
            self.assertTrue(expected)
            
            # check IDs-only reads and counts
            items = list(eds.Read("BestHitIonInstanceItem", properties=[], query="BestHitType CONTAINS 2"))
            self.assertEqual(sorted(item.IDs for item in items), sorted(expected))
            self.assertEqual(eds.Count("BestHitIonInstanceItem", query="BestHitType CONTAINS 2"), len(expected))
            for item in items:
                self.assertFalse(item.HasProperty("BestHitType"))
    
    
    def test_read_connected_flags(self):
        """Tests whether ReadConnected supports negated flags queries."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get parent and expected IDs
            parent = next(eds.Read("Compounds", properties=[], query="ID = 1"))
            values = list(eds.ReadConnected("BestHitIonInstanceItem", parent, properties=["BestHitType"]))
            self.assertTrue(values)
            expected = [item.IDs for item in values if item.BestHitType is not None and not item.BestHitType.Contains(2)]
            
            # check connected selection
            items = list(eds.ReadConnected("BestHitIonInstanceItem", parent, properties=[], query="BestHitType NOT CONTAINS 2"))
            self.assertEqual(sorted(item.IDs for item in items), sorted(expected))
    
    
    def _read_flags(self, query, names=None, flags=(None, 0, 1, 2, 3, 6, 7)):
        """Runs a parsed query against integer flags."""
        
        # parse query
        parsed = pyeds.eds.EDSQuery(query).parse(names)
        
        # test on DB in memory
        with closing(sqlite3.connect(":memory:")) as db:
            
            # init DB
            db.execute("CREATE TABLE data (Flags INTEGER)")
            db.executemany("INSERT INTO data VALUES (?)", [(flag,) for flag in flags])
            
            # execute the generated SQL with its original parameter types
            order = parsed['orderby'] or "ORDER BY Flags"
            sql = "SELECT Flags FROM data WHERE %s %s %s" % (parsed['constraint'], order, parsed['limit'])
            
            return [row[0] for row in db.execute(sql, parsed['values'])]


# run test case
if __name__ == "__main__":
    unittest.main(verbosity=2)
