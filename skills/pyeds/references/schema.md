# Schema discovery with `pyeds.Report` and `pyeds.Summary`

Each result file describes its own schema. Read the schema before you write any
query, because names and available entities depend on the software version and
on the processing workflow.

## Quick inspection (CLI)

Resolve `scripts/inspection.py` relative to the directory containing the
installed `SKILL.md`. Replace `<skill-dir>` below with that absolute directory
and `<result-file>` with the absolute path to the user's result file. The
commands work from any current working directory.

```
python "<skill-dir>/scripts/inspection.py" "<result-file>"                     # all entities: name | display name | ID columns | count
python "<skill-dir>/scripts/inspection.py" "<result-file>" -e ENTITY           # columns and connections of one entity
python "<skill-dir>/scripts/inspection.py" "<result-file>" -e ENTITY -s        # same plus 3 sample rows (heavy columns skipped)
python "<skill-dir>/scripts/inspection.py" "<result-file>" -p FROM TO [VIA..]  # schema path between entities
python "<skill-dir>/scripts/inspection.py" "<result-file>" -w                  # workflows, nodes and parameters
python "<skill-dir>/scripts/inspection.py" "<result-file>" --enums             # enum types and their values
python "<skill-dir>/scripts/inspection.py" "<result-file>" --maps              # distribution maps (per-file boxes, tag slots)
```

`ENTITY` may be a real name or a display name. The script only reads the file.
The column table includes `Available`: `False` marks a defined column whose
backing storage or owning entity is unavailable. Such columns cannot be
explicitly selected or used for filtering.

## Report

`pyeds.Report(path)` loads the schema and closes the file. Inside an open
`EDS`, use `eds.Report` instead.

| Member | Description |
| --- | --- |
| `Path`, `ViewFilePath` | Result file path, and view file path (`Path + "View"`). |
| `HasViewFile()` | `True` if the view file exists. |
| `DataTypes` | All entities (`DataType`). |
| `Connections` | All connections (`DataTypeConnection`). |
| `Workflows` | All workflows (`Workflow`). |
| `EnumDataTypes` | All enum definitions (`EnumDataType`). |
| `DataDistributionMaps` | All distribution maps (`DataDistributionMap`), for example per-file areas and tags. |
| `GetDataType(name)`, `HasDataType(name)` | Look up an entity by real or display name. `GetDataType` raises `KeyError` if the entity is missing. |
| `GetConnection(name1, name2)` | Connection between two entities. |
| `HasConnection(name1, name2)` | Checks for a direct schema connection by real or display names. Returns `False` if either entity or the connection is missing. |
| `Backup(result=True, view=True)` | Timestamped `.bak` copies (see [editing.md](editing.md)). |

```python
import pyeds

report = pyeds.Report("data.cdResult")

for dt in sorted(report.DataTypes, key=lambda d: d.Name):
    print(dt.Name, "|", dt.DisplayName, "|", [c.ColumnName for c in dt.IDColumns])
```

## DataType

| Member | Description |
| --- | --- |
| `Name`, `DisplayName`, `Description`, `TableName`, `GUID` | Identification. |
| `IDColumns` | ID columns in ID order (matches `item.IDs`). |
| `Columns` | All `PropertyColumn`s. |
| `Connections` | Direct `DataTypeConnection`s. |
| `IsAvailable` | Whether the entity's backing table is available. |
| `GetColumn(name)`, `HasColumn(name)` | Look up a column by real or display name. |
| `GetColumns(data_purpose=None)` | Columns, optionally filtered by data purpose. |
| `GetConnection(name)`, `HasConnection(name)` | Direct connection to another entity. |

```python
report = pyeds.Report("data.cdResult")
dt = report.GetDataType("Compounds")

for col in dt.Columns:
    special = col.SpecialValueTypeName or ""
    print(f"{col.ColumnName:35} {col.DisplayName:30} {col.CustomDataType.Name:8} {special:16} {col.DataPurpose or ''}")

for conn in dt.Connections:
    other = conn.DataType2 if conn.DataType1 is dt else conn.DataType1
    print("->", other.Name, [c.ColumnName for c in conn.Columns])
```

## PropertyColumn

| Member | Description |
| --- | --- |
| `ColumnName` | Real column name. Use it in code. |
| `DisplayName`, `Description` | Names shown in the Discoverer UI. |
| `DataPurpose` | Semantic tag, for example `ResultItemDataPurpose/RetentionTime`. Stable across versions, so it's useful for generic code. |
| `CustomDataType.Name` | Base type: `Int`, `Int64`, `Double`, `String`, `Boolean`, `Binary`, ... |
| `SpecialValueTypeName` | `Enum`, `DataDistribution`, ... or `None`. |
| `SpecialValueType` | The `EnumDataType` or `DataDistributionMap` definition. |
| `FormatString` | Display format, for example `F5`. |
| `IsIDColumn` | `True` for ID columns. |
| `IsInViewFile` | `True` if the value is stored in the view file (`Checked`, `Tags`). |
| `IsAvailable` | Whether the column's backing storage is available. Its owning entity must also be available. |

To find a column by meaning rather than by name:

```python
report = pyeds.Report("data.cdResult")
dt = report.GetDataType("ConsolidatedUnknownCompoundItem")
rt_columns = dt.GetColumns("ResultItemDataPurpose/RetentionTime")
print([c.ColumnName for c in rt_columns])
```

## DataTypeConnection

| Member | Description |
| --- | --- |
| `DataType1`, `DataType2` | Connected entities. |
| `TableName` | Link table name. |
| `IDColumns`, `Columns` | Columns of the link table. Non-ID columns (for example rank or score) are merged into items read through `ReadConnected` or `ReadHierarchy`. |
| `GetColumn(name)`, `HasColumn(name)` | Column lookup. |

## Enums and distribution maps

```python
report = pyeds.Report("data.cdResult")

for enum in report.EnumDataTypes:
    print(enum.Name, enum.IsFlagsEnum, [(e.Value, e.DisplayName) for e in enum.Elements])

for ddmap in report.DataDistributionMaps:
    print(ddmap.Name, ddmap.SemanticTerms, [b.Name for b in ddmap.Boxes], [l.Name for l in ddmap.Levels])
```

The tags definition is the map whose `SemanticTerms` is
`"ResultItemDataPurpose/Tags"`. Its boxes are the tag slots (`Name`, `Color`,
`ColorRGBA`, `Index`).

## Workflows

```python
report = pyeds.Report("data.cdResult")

for wf in report.Workflows:
    print(wf.ID, wf.Name, wf.Software, wf.Date)
    
    for node in wf.Nodes:
        print("  ", node.ID, node.DisplayName, node.ParentNodes)
        
        for param in node.Parameters:
            print("     ", param.DisplayName, "=", param.DisplayValue)
    
    for msg in wf.Messages:
        print("   [", msg.Time, msg.NodeName, "]", msg.Message)
```

| Class | Members |
| --- | --- |
| `Workflow` | `ID`, `GUID`, `Name`, `Description`, `Type`, `Level`, `Version`, `Date` (datetime), `State`, `Study`, `User`, `Software`, `Machine`, `XML`, `Nodes`, `Messages`, `GetNode(id)` |
| `WorkflowNode` | `ID`, `GUID`, `Name`, `DisplayName`, `Description`, `Category`, `Publisher`, `MainVersion`, `MinorVersion`, `ParentNodes` (tuple of IDs), `State`, `Parameters` |
| `WorkflowNodeParam` | `Name`, `DisplayName`, `Category`, `Purpose`, `Value`, `DisplayValue` |
| `WorkflowMessage` | `ID`, `WorkflowID`, `Level`, `NodeName`, `Time` (datetime), `Kind`, `Message` |

Input files are ordinary data: `eds.Read("WorkflowInputFile")` (display name
`Input Files`). In the sample, the IDs are `WorkflowID`, `WorkflowLevel` and
`FileID`, and the file name is in `FileName`.

## Summary (HTML)

```python
pyeds.Summary("data.cdResult").ShowAll()         # schema graph, entities, connections, enums, maps and workflows
pyeds.Summary("data.cdResult").ShowSchema()      # schema only
pyeds.Summary("data.cdResult").ShowWorkflows()   # workflows only
```

The `Show*` methods write HTML into `folder` (default `summary_data`) and open a
browser. To build a custom page without opening a browser:

```python
with pyeds.Summary("data.cdResult", folder="summary_out") as summary:
    summary.InsertHeader("Compounds")
    summary.InsertDataTypeColumns("ConsolidatedUnknownCompoundItem")
    summary.InsertDataTypeConnections("ConsolidatedUnknownCompoundItem")

# result: summary_out/index.html (+ styles.css)
```

Builder methods: `InsertHeader(text)`, `InsertGraph(show_enums=True, show_ddmaps=True)`,
`InsertDataTypes()`, `InsertDataTypesDetails()`, `InsertDataTypeColumns(name)`,
`InsertDataTypeConnections(name)`, `InsertConnections()`, `InsertConnectionsDetails()`,
`InsertConnectionColumns(name1, name2)`, `InsertEnums()`, `InsertEnumsDetails()`,
`InsertEnumElements(enum_id)`, `InsertDistributionMaps()`, `InsertDistributionMapsDetails()`,
`InsertDistributionMapBoxes(ddmap_id)`, `InsertDistributionMapLevels(ddmap_id)`,
`InsertWorkflows()`, `InsertWorkflowsDetails()`, `InsertWorkflowNodes(workflow_id)`,
`InsertWorkflowNodeParams(workflow_id, node_id)`, `InsertWorkflowMessages(workflow_id)`,
`OpenSection()` and `CloseSection()`.
