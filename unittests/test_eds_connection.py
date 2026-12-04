#  Created by Martin Strohalm, Thermo Fisher Scientific

import unittest
import pyeds


class TestCase(unittest.TestCase):
    """Test case for pyeds.EDS and pyeds.Report classes."""
    
    
    def setUp(self):
        """Prepare test case data."""
        
        self.result_file = r"./data.cdResult"
    
    
    def test_has_connection(self):
        """Tests whether HasConnection works correctly."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # check stored names
            self.assertTrue(eds.HasConnection("ConsolidatedUnknownCompoundItem", "ChemSpiderResultItem"))
            
            # check display names
            self.assertTrue(eds.HasConnection("Compounds", "ChemSpider Results"))
            
            # check mixed names
            self.assertTrue(eds.HasConnection("Compounds", "ChemSpiderResultItem"))
            
            # check reversed connection
            self.assertTrue(eds.HasConnection("ChemSpiderResultItem", "ConsolidatedUnknownCompoundItem"))
            
            # check missing direct connection
            self.assertFalse(eds.HasConnection("Compounds", "XicTraceItem"))
            
            # check missing entities
            self.assertFalse(eds.HasConnection("NotAnEntity", "Compounds"))
            self.assertFalse(eds.HasConnection("Compounds", "NotAnEntity"))
            self.assertFalse(eds.HasConnection("NotAnEntity", "NotAnEntity"))
    
    
    def test_report_has_connection(self):
        """Tests whether Report.HasConnection works correctly."""
        
        report = pyeds.Report(self.result_file)
        
        # check stored names
        self.assertTrue(report.HasConnection("ConsolidatedUnknownCompoundItem", "ChemSpiderResultItem"))
        
        # check display names
        self.assertTrue(report.HasConnection("Compounds", "ChemSpider Results"))
        
        # check mixed names
        self.assertTrue(report.HasConnection("Compounds", "ChemSpiderResultItem"))
        
        # check reversed connection
        self.assertTrue(report.HasConnection("ChemSpiderResultItem", "ConsolidatedUnknownCompoundItem"))
        
        # check missing direct connection
        self.assertFalse(report.HasConnection("Compounds", "XicTraceItem"))
        
        # check missing entities
        self.assertFalse(report.HasConnection("NotAnEntity", "Compounds"))
        self.assertFalse(report.HasConnection("Compounds", "NotAnEntity"))
        self.assertFalse(report.HasConnection("NotAnEntity", "NotAnEntity"))


# run test case
if __name__ == "__main__":
    unittest.main(verbosity=2)
