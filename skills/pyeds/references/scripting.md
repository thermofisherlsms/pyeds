# Discoverer Scripting Node (`pyeds.scripting`)

The Scripting Node (a post-processing node in Compound Discoverer and Proteome
Discoverer) runs an external script during workflow processing. Discoverer
passes a JSON file with the inputs. The script reads the current result with
`pyeds.EDS`, computes new data and writes a response JSON plus tab-separated
tables, which Discoverer then imports as **new tables, new columns or new
connections**. This is the supported way to add computed data to a result.

`pyeds.scripting` must be imported explicitly: `import pyeds.scripting`.

## Discoverer setup

- **Path to Executable**: the full path of the Python interpreter (or venv
  interpreter) that has pyeds installed, for example
  `C:\Program Files\Python311\python.exe`.
- **Command Line Arguments**: `"C:\path\to\script.py" %NODEARGS%`. Discoverer
  replaces `%NODEARGS%` with the path of the input JSON.
- Node parameters entered in the UI are available in
  `node_args.NodeParameters` (all values are strings).

## Skeleton

```python
import sys
import pyeds
import pyeds.scripting as ps

def main():
    
    node_args = ps.NodeArgs(sys.argv)            # sys.argv[1] = JSON path, or "-devel" for ./node_args.json

    # 1) read inputs
    with pyeds.EDS(node_args.ResultFilePath) as eds:
        compounds = list(eds.Read("ConsolidatedUnknownCompoundItem", properties=["MolecularWeight"]))

    # 2) define the response
    response = ps.Response(node_args.ExpectedResponsePath)

    table = response.AddTable("Compounds")                     # existing table -> adds columns
    table.AddColumn("ID", ps.INT, ps.ID)                       # all ID columns of the existing table
    table.AddColumn("MZ [M+H]", ps.FLOAT, FormatString="F5", PositionAfter="Calc. MW")

    # 3) fill rows (same order as the columns)
    for c in compounds:
        table.AddRowData(c.ID, c.MolecularWeight + 1.007276)

    # 4) write response JSON and data files
    response.Export()

if __name__ == "__main__":
    main()
```

## NodeArgs

| Member | Description |
| --- | --- |
| `ResultFilePath` | Result file to read with `pyeds.EDS`. |
| `ExpectedResponsePath` | Path where the response JSON must be written. Data files go to the same folder. |
| `CurrentWorkflowID` | ID of the workflow that is currently running. |
| `NodeParameters` | `{name: str}` node parameters. |
| `Tables`, `GetTable(name)` | Definitions of tables exported by Discoverer to the node (name, `DataFile`, columns). These are metadata only; read the TSV `DataFile` yourself if needed. |
| `IsDevel`, `Path`, `Version`, `Args` | Protocol details. |

For local development, run `python script.py -devel` in a folder that contains a
`node_args.json` (copy one from a real run, or write a minimal one with
`ResultFilePath` and `ExpectedResponsePath`).

## Response, Table and Column

| API | Description |
| --- | --- |
| `Response(path)` | Response definition. `path` = `node_args.ExpectedResponsePath`. |
| `response.AddTable(name)` | New table, or an existing table (to add columns). Returns a `Table`. |
| `response.AddConnection(name, first_table, second_table)` | Connection table between two tables (display names). |
| `response.GetTable(name)`, `response.Tables` | Access defined tables. |
| `table.AddColumn(name, data_type, id_name=None, **options)` | Defines a column. Add columns in the same order as the row values. |
| `table.AddRowData(*values)` | Adds one row. The number of values must equal the number of columns. |
| `response.Export()` | Writes the response JSON (`ExportResponse()`) and all table files (`ExportTables()`). |

Constants in `pyeds.scripting`:

- Data types: `INT`, `LONG`, `FLOAT`, `STRING`, `BOOLEAN`.
- ID roles: `ID`, `WORKFLOW_ID`, `OTHER`.
- Plot types: `NUMERIC`, `CATEGORICAL`, `ORDINAL`.

Column options (keyword arguments): `FormatString` (for example `"F2"`),
`PositionAfter`, `PositionBefore` (display name of an existing column),
`RelativePosition` (int), `DataGroupName`, `SpecialCellRenderer`, `PlotType`
and `DataPurpose`.

## Rules for tables and connections

- **New table:** define its own ID column(s) (`ps.ID`, and optionally
  `ps.WORKFLOW_ID`) and give every row a unique ID.
- **New columns in an existing table:** use the table's display name
  (for example `"Compounds"`) and include **all** of its ID columns with
  matching roles. For example, `"Predicted Compositions"` needs both `ID`
  (`ps.ID`) and `WorkflowID` (`ps.WORKFLOW_ID`). Check the IDs with the schema
  inspector.
- **Connection table:** ID columns must be named `"<Table display name> <ID column>"`,
  for example `"Unique Formulas ID"`, `"Compounds ID"` and
  `"Predicted Compositions WorkflowID"`. Include every ID column of both
  connected tables. Extra non-ID columns become connection properties. Use
  `ps.STRING` for these connection properties.
- `AddRowData` writes values with `str(value)`, so convert `None` to `""` and
  remove tabs and newlines from strings yourself.
- Table names may not contain `\ / : * ? " < > |`. Invalid characters are
  replaced in the data file names.

## Complete example

This example reads compounds and their predicted compositions, creates a
"Unique Formulas" table, adds a "# Compositions" column to Compounds, and links
the new formulas to both existing tables. The formula-to-compound connection
also carries rank and spectral-fit values.

It assumes that `Compounds` has the ID column `ID`, and `Predicted Compositions`
has `ID` and `WorkflowID`, with readable `Formula`, `Rank` and `SpectralFit`
properties. Inspect the input schema first and adapt these names if necessary.
Save the code as `my_node.py` to use the local testing instructions below.

```python
import sys
import pyeds
import pyeds.scripting as ps


def main():

    node_args = ps.NodeArgs(sys.argv)
    response = ps.Response(node_args.ExpectedResponsePath)

    formulas = response.AddTable("Unique Formulas")
    formulas.AddColumn("ID", ps.INT, ps.ID)
    formulas.AddColumn("Formula", ps.STRING)

    counts = response.AddTable("Compounds")
    counts.AddColumn("ID", ps.INT, ps.ID)
    counts.AddColumn("# Compositions", ps.INT)

    compound_links = response.AddConnection("Formulas_Compounds", "Unique Formulas", "Compounds")
    compound_links.AddColumn("Unique Formulas ID", ps.INT, ps.ID)
    compound_links.AddColumn("Compounds ID", ps.INT, ps.ID)
    compound_links.AddColumn("Formula Rank", ps.STRING)
    compound_links.AddColumn("Formula SFit", ps.STRING)

    composition_links = response.AddConnection("Formulas_Compositions", "Unique Formulas", "Predicted Compositions")
    composition_links.AddColumn("Unique Formulas ID", ps.INT, ps.ID)
    composition_links.AddColumn("Predicted Compositions ID", ps.INT, ps.ID)
    composition_links.AddColumn("Predicted Compositions WorkflowID", ps.INT, ps.WORKFLOW_ID)

    formula_ids = {}
    scores = {}
    composition_ids = set()

    with pyeds.EDS(node_args.ResultFilePath) as eds:
        
        compounds = eds.ReadHierarchy(["Compounds", "Predicted Compositions"],
            properties = {"Compounds": [], "Predicted Compositions": ["Formula", "Rank", "SpectralFit"]})

        for compound in compounds:
            counts.AddRowData(compound.ID, len(compound.Children))

            for composition in compound.Children:
                formula = composition.Formula
                if not formula:
                    continue

                if formula not in formula_ids:
                    formula_ids[formula] = len(formula_ids) + 1
                    formulas.AddRowData(formula_ids[formula], formula)

                formula_id = formula_ids[formula]
                scores[(formula_id, compound.ID)] = (composition.Rank, composition.SpectralFit)
                composition_ids.add((formula_id, composition.ID, composition.WorkflowID))

    for (formula_id, compound_id), values in sorted(scores.items()):
        rank, fit = ("" if value is None else str(value) for value in values)
        compound_links.AddRowData(formula_id, compound_id, rank, fit)

    for formula_id, composition_id, workflow_id in sorted(composition_ids):
        composition_links.AddRowData(formula_id, composition_id, workflow_id)

    response.Export()


if __name__ == "__main__":
    main()
```

## Testing locally

```python
import json, os, subprocess, sys, tempfile

work = tempfile.mkdtemp()

args = {
    "ResultFilePath": os.path.abspath("data.cdResult"),
    "ExpectedResponsePath": os.path.join(work, "node_response.json"),
    "CurrentWorkflowID": 1,
    "NodeParameters": {},
    "Tables": [],
}

with open(os.path.join(work, "node_args.json"), "w") as f:
    json.dump(args, f)

subprocess.run([sys.executable, os.path.abspath("my_node.py"), os.path.join(work, "node_args.json")], check=True)

print(open(args["ExpectedResponsePath"]).read())
```

Check the response JSON and the `.txt` table files it lists before you run the
node in Discoverer.
