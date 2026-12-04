#  Created by Martin Strohalm, Thermo Fisher Scientific

import unittest
from unittest.mock import patch
import pyeds


class TestCase(unittest.TestCase):
    """Test case for pyeds.EDS class."""
    
    
    def setUp(self):
        """Prepare test case data."""
        
        self.result_file = r"./data.cdResult"
    
    
    def test_read_view_filter_unselected(self):
        """Tests whether Read can filter unselected view properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get expected items
            expected = list(eds.Read("Compounds", properties=["Name", "Checked"], query="Checked = 1", order="ID"))
            self.assertTrue(expected)
            ids = [item.IDs for item in expected]
            
            # check selected properties
            items = list(eds.Read("Compounds", properties=["Name"], query="Checked = 1", order="ID"))
            self.assertEqual([item.IDs for item in items], ids)
            for item in items:
                self.assertTrue(item.HasProperty("Name"))
                self.assertFalse(item.HasProperty("Checked"))
            
            # check excluded property
            items = list(eds.Read("Compounds", exclude=["Checked"], query="Checked = 1", order="ID"))
            self.assertEqual([item.IDs for item in items], ids)
            for item in items:
                self.assertTrue(item.HasProperty("Name"))
                self.assertFalse(item.HasProperty("Checked"))
            
            # check excluded selected property
            items = list(eds.Read("Compounds", properties=["Name", "Checked"], exclude=["Checked"], query="Checked = 1", order="ID"))
            self.assertEqual([item.IDs for item in items], ids)
            for item in items:
                self.assertTrue(item.HasProperty("Name"))
                self.assertFalse(item.HasProperty("Checked"))
    
    
    def test_read_view_sort_unselected(self):
        """Tests whether Read can sort by unselected view properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # check order argument
            expected = list(eds.Read("Compounds", properties=["Name", "Checked"], order="Checked", desc=True, limit=10))
            items = list(eds.Read("Compounds", properties=["Name"], exclude=["Checked"], order="Checked", desc=True, limit=10))
            self.assertTrue(expected)
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertFalse(item.HasProperty("Checked"))
            
            # check query order
            query = "ORDER BY 'Checked' DESC, ID"
            expected = list(eds.Read("Compounds", properties=["Name", "Checked"], query=query, limit=10))
            items = list(eds.Read("Compounds", properties=["Name"], exclude=["Checked"], query=query, limit=10))
            self.assertTrue(expected)
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertFalse(item.HasProperty("Checked"))
    
    
    def test_read_view_empty_properties(self):
        """Tests whether IDs-only reads support view filtering and sorting."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # check filtered selection
            query = "Checked = 1 ORDER BY Checked DESC, ID"
            expected = list(eds.Read("Compounds", properties=["ID", "Checked"], query=query))
            self.assertTrue(expected)
            items = list(eds.Read("Compounds", properties=[], exclude=["Checked"], query=query))
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertEqual({p.Type.ColumnName for p in item.Properties}, {"ID"})
            
            # check sorted selection
            query = "ORDER BY Checked DESC, ID"
            expected = list(eds.Read("Compounds", properties=["ID", "Checked"], query=query, limit=3))
            items = list(eds.Read("Compounds", properties=[], query=query, limit=3))
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertEqual({p.Type.ColumnName for p in item.Properties}, {"ID"})
    
    
    def test_read_view_display_name(self):
        """Tests whether Read accepts display names for unselected view properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get expected items
            expected = list(eds.Read("Compounds", properties=["Name", "Checked"], query="Checked = 1", order="ID"))
            
            # change display name
            column = eds.Report.GetDataType("Compounds").GetColumn("Checked")
            column.Unlock()
            column.DisplayName = "Review State"
            column.Lock()
            
            # read items
            items = list(eds.Read("Compounds", properties=["Name"], query="'Review State' = 1 ORDER BY 'Checked' DESC, ID"))
            self.assertTrue(expected)
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertFalse(item.HasProperty("Checked"))
    
    
    def test_read_connected_view_filter_unselected(self):
        """Tests whether ReadConnected can filter unselected view properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get parent
            parent = next(eds.Read("Compounds", properties=["ID"], query="ID = 1"))
            
            # get expected items
            query = "Checked = 0 ORDER BY Checked DESC, WorkflowID, ID"
            expected = list(eds.ReadConnected("UnknownCompoundInstanceItem", parent, properties=["ID", "Checked"], query=query))
            
            # read items
            items = list(eds.ReadConnected("UnknownCompoundInstanceItem", parent, properties=["ID"], exclude=["Checked"], query=query))
            
            self.assertTrue(expected)
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertEqual(len(item.IDs), 2)
                self.assertFalse(item.HasProperty("Checked"))
    
    
    def test_read_connected_empty_properties(self):
        """Tests whether IDs-only connected reads retain composite IDs."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get parent and ID columns
            parent = next(eds.Read("Compounds", properties=["ID"], query="ID = 1"))
            data_type = eds.Report.GetDataType("UnknownCompoundInstanceItem")
            id_columns = [c.ColumnName for c in data_type.IDColumns]
            
            # get expected items
            query = "Checked = 0 ORDER BY Checked DESC, WorkflowID, ID"
            expected = list(eds.ReadConnected(data_type.Name, parent, properties=["ID", "Checked"], query=query))
            self.assertTrue(expected)
            
            # check empty selection and excluded IDs
            items = list(eds.ReadConnected(data_type.Name, parent, properties=[], exclude=id_columns, query=query))
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertEqual(len(item.IDs), 2)
                self.assertEqual({p.Type.ColumnName for p in item.Properties}, set(id_columns))
    
    
    def test_read_hierarchy_view_filter_unselected(self):
        """Tests whether ReadHierarchy can filter unselected view properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # init path
            path = ["Compounds", "UnknownCompoundInstanceItem"]
            queries = {path[0]: "ID = 1", path[1]: "Checked = 0"}
            orders = {path[1]: "Checked"}
            
            # get expected items
            expected = list(eds.ReadHierarchy(path, queries=queries, orders=orders, properties={path[0]: ["ID"], path[1]: ["ID", "Checked"]}))
            
            # read items
            items = list(eds.ReadHierarchy(path, queries=queries, orders=orders, properties={path[0]: ["ID"], path[1]: ["ID"]}))
            
            self.assertTrue(expected[0].Children)
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            self.assertEqual([item.IDs for item in items[0].Children], [item.IDs for item in expected[0].Children])
            for item in items[0].Children:
                self.assertFalse(item.HasProperty("Checked"))
    
    
    def test_read_hierarchy_empty_properties(self):
        """Tests whether hierarchy levels support IDs-only selections."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get expected items
            path = ["Compounds", "UnknownCompoundInstanceItem"]
            queries = {path[0]: "ID = 1", path[1]: "Checked = 0 ORDER BY Checked DESC, WorkflowID, ID"}
            expected = list(eds.ReadHierarchy(path, queries=queries, properties={path[0]: ["ID"], path[1]: ["ID", "Checked"]}))
            self.assertTrue(expected[0].Children)
            
            # check empty selections
            items = list(eds.ReadHierarchy(path, queries=queries, properties={path[0]: [], path[1]: []}))
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            self.assertEqual([item.IDs for item in items[0].Children], [item.IDs for item in expected[0].Children])
            for item in items:
                self.assertEqual({p.Type.ColumnName for p in item.Properties}, {"ID"})
                for child in item.Children:
                    self.assertEqual({p.Type.ColumnName for p in child.Properties}, {"WorkflowID", "ID"})
    
    
    def test_read_hierarchy_skipped_properties(self):
        """Tests whether skipped hierarchy levels avoid unnecessary view joins."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get expected items
            path = ["Compounds", "UnknownCompoundInstanceItem"]
            parent = next(eds.Read(path[0], properties=["ID"], query="ID = 1"))
            expected = list(eds.ReadConnected(path[1], parent, properties=["ID"]))
            self.assertTrue(expected)
            
            # check skipped parent and empty child selection
            with patch.object(eds.Report, "AttachViewFile", wraps=eds.Report.AttachViewFile) as attach:
                items = list(eds.ReadHierarchy(path, keep=[path[1]], queries={path[0]: "ID = 1"}, properties={path[1]: []}))
                attach.assert_not_called()
            
            self.assertEqual([item.IDs for item in items], [item.IDs for item in expected])
            for item in items:
                self.assertEqual({p.Type.ColumnName for p in item.Properties}, {"WorkflowID", "ID"})
    
    
    def test_read_main_columns_without_view_joins(self):
        """Tests whether Read avoids view joins for main-file properties and literals."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # check view attachment
            with patch.object(eds.Report, "AttachViewFile", wraps=eds.Report.AttachViewFile) as attach:
                list(eds.Read("Compounds", properties=[], limit=3))
                list(eds.Read("Compounds", properties=["Name"], query="Name != ''", order="ID", limit=3))
                list(eds.Read("Compounds", properties=["Name"], query="Name = 'Checked'", order="ID", limit=3))
                attach.assert_not_called()
    
    
    def test_read_unknown_columns(self):
        """Tests whether Read rejects unknown selected, excluded and query columns."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # check selected column
            with self.assertRaises(KeyError):
                list(eds.Read("Compounds", properties=["NotAColumn"]))
            
            # check excluded column
            with self.assertRaises(KeyError):
                list(eds.Read("Compounds", exclude=["NotAColumn"]))
            
            # check queried column
            with self.assertRaises(KeyError):
                list(eds.Read("Compounds", properties=["Name"], query="NotAColumn = 1"))
            
            # check order column
            with self.assertRaises(KeyError):
                list(eds.Read("Compounds", properties=["Name"], order="NotAColumn"))
    
    
    def test_read_required_column_unavailable(self):
        """Tests whether explicit selection requires available columns."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # disable column
            column = eds.Report.GetDataType("Compounds").GetColumn("Name")
            column.Unlock()
            column.DisplayName = "Compound Name"
            column.Disable()
            column.Lock()
            
            # check column name
            with self.assertRaisesRegex(ValueError, "Column.*Name"):
                list(eds.Read("Compounds", properties=["Name"], limit=1))
            
            # check display name
            with self.assertRaisesRegex(ValueError, "Column.*Name"):
                list(eds.Read("Compounds", properties=["Compound Name"], limit=1))
            
            # check excluded column
            items = list(eds.Read("Compounds", properties=["Compound Name"], exclude=["Name"], limit=1))
            self.assertTrue(items)
            self.assertFalse(items[0].HasProperty("Name"))
            
            # check queried column
            with self.assertRaisesRegex(ValueError, "Column.*Name"):
                list(eds.Read("Compounds", properties=["ID"], exclude=["Name"], query="Name != ''"))
            
            # check default selection
            items = list(eds.Read("Compounds", limit=1))
            self.assertTrue(items)
            self.assertFalse(items[0].HasProperty("Name"))
            
            # check empty selection
            items = list(eds.Read("Compounds", properties=[], limit=1))
            self.assertTrue(items)
            self.assertEqual({p.Type.ColumnName for p in items[0].Properties}, {"ID"})
    
    
    def test_read_id_column_unavailable(self):
        """Tests whether IDs remain required even when excluded."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # disable column
            column = eds.Report.GetDataType("Compounds").GetColumn("ID")
            column.Unlock()
            column.Disable()
            column.Lock()
            
            # check excluded ID
            with self.assertRaisesRegex(ValueError, "Column.*ID"):
                list(eds.Read("Compounds", properties=["Name"], exclude=["ID"], limit=1))
            
            with self.assertRaisesRegex(ValueError, "Column.*ID"):
                list(eds.Read("Compounds", properties=[], exclude=["ID"], limit=1))
    
    
    def test_read_main_column_unavailable(self):
        """Tests whether Read rejects unavailable main-file columns and sources."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # disable column
            data_type = eds.Report.GetDataType("Compounds")
            column = data_type.GetColumn("Name")
            column.Unlock()
            column.Disable()
            column.Lock()
            
            # check queried column
            with self.assertRaisesRegex(ValueError, "Column.*Name"):
                list(eds.Read("Compounds", properties=["ID"], query="Name != ''"))
            
            # check order column
            with self.assertRaisesRegex(ValueError, "Column.*Name"):
                list(eds.Read("Compounds", properties=["ID"], order="Name"))
            
            # disable source
            column.Unlock()
            column.IsAvailable = True
            column.Lock()
            data_type.Unlock()
            data_type.IsAvailable = False
            data_type.Lock()
            
            # check unavailable source
            with self.assertRaisesRegex(ValueError, "Column is not available"):
                list(eds.Read("Compounds", properties=["ID"], query="Name != ''"))
    
    
    def test_read_connection_column_unavailable(self):
        """Tests whether ReadConnected rejects unavailable connection properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # get parent
            parent = next(eds.Read("Compounds", properties=["ID"], query="ID = 1"))
            
            # disable connection column
            data_type = eds.Report.GetDataType("ChemSpiderResultItem")
            connection = data_type.GetConnection("Compounds")
            column = connection.GetColumn("DeltaMassInPPM")
            column.Unlock()
            column.Disable()
            column.Lock()
            
            # check queried column
            with self.assertRaisesRegex(ValueError, "Column.*DeltaMassInPPM"):
                list(eds.ReadConnected("ChemSpiderResultItem", parent, properties=["ChemSpiderID"], query="DeltaMassInPPM > 0"))
    
    
    def test_read_view_column_unavailable(self):
        """Tests whether Read rejects unavailable view properties."""
        
        with pyeds.EDS(self.result_file) as eds:
            
            # check missing view file
            with patch.object(eds.Report, "HasViewFile", return_value=False):
                with self.assertRaisesRegex(IOError, "view file is not available"):
                    list(eds.Read("Compounds", properties=["Name"], query="Checked = 1"))
                
                with self.assertRaisesRegex(IOError, "view file is not available"):
                    list(eds.Read("Compounds", properties=["Name"], order="Checked"))
            
            # check view column without a backing table
            column = eds.Report.GetDataType("Compounds").GetColumn("Comments")
            self.assertFalse(column.IsAvailable)
            with self.assertRaisesRegex(ValueError, "Column.*Comments"):
                list(eds.Read("Compounds", properties=["Name"], query="Comments IS NULL"))


# run test case
if __name__ == "__main__":
    unittest.main(verbosity=2)
