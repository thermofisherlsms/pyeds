# Reading data with `pyeds.EDS`

## Opening files

```python
import pyeds

with pyeds.EDS("data.cdResult") as eds:      # opens a connection for reading
    print(eds.Report.Path, eds.Report.HasViewFile())
```

`EDS(path)` constructs a `Report`, temporarily opens the file to load its schema,
and closes that initial connection. Schema metadata is available immediately
after construction. Entering `with` (or calling `Open()`) reopens the connection
for queries; leaving the block (or calling `Close()`) closes it. One `EDS`
instance can be reused in several `with` blocks. Use `with eds, review:` to open
an `EDS` and a `Review` together.

## Method reference

| Method | Returns | Notes |
| --- | --- | --- |
| `Count(entity, query=None)` | `int` | Number of matching items. Ignores `ORDER BY`, `LIMIT` and `OFFSET` clauses in the query. |
| `CountConnections(entity1, entity2, query=None)` | `int` | Number of matching link rows between two entities. Ignores `ORDER BY`, `LIMIT` and `OFFSET` clauses in the query. |
| `Read(entity, query=None, properties=None, exclude=None, order=None, desc=False, limit=None, offset=0)` | generator of `EntityItem` | Main reading method. |
| `ReadConnected(entity, parent, query=None, properties=None, exclude=None, order=None, desc=False, limit=None, offset=0)` | generator of `EntityItem` | Items of `entity` connected to the `parent` item. Connection properties are merged into each item. |
| `ReadHierarchy(path, parent=None, keep=None, queries=None, properties=None, excludes=None, orders=None, descs=None, limits=None, offsets=None)` | generator of `EntityItem` with `Children` | Multi-level tree along `path`. |
| `ReadMany(entity, ids, properties=None, exclude=None)` | generator of `EntityItem` | One read per ID tuple (or per item, whose `IDs` are used). |
| `GetPath(from_entity, to_entity, via=())` | `tuple` of entity names | Shortest path in the schema graph. |
| `HasEntity(entity)` | `bool` | Checks whether a data type exists. |
| `HasConnection(entity1, entity2)` | `bool` | Checks for a direct schema connection. Returns `False` if either entity or the connection is missing. |
| `Report` | `pyeds.Report` | Schema access, see [schema.md](schema.md). |

Arguments:

- `entity`: real name or display name of the data type.
- `query`: filter string in the PyEDS query language (see below).
- `properties`: names of the properties to read. ID columns are always added.
  Omit this argument or pass `None` to read all available properties. An empty
  list (`properties=[]`) reads only IDs, including all parts of composite IDs.
  Columns used for filtering or sorting are available to the query without
  being added to the output selection.
- `exclude`: names of properties to skip. Use it to skip heavy columns.
- `order`: a single property name to sort by. `desc=True` reverses the order.
  To sort by several columns, put `ORDER BY a DESC, b` in the query instead.
- `limit` / `offset`: paging.

`ReadHierarchy` takes the per-level options `queries`, `properties`,
`excludes`, `orders`, `descs`, `limits` and `offsets` as dictionaries keyed by
entity name. A value that isn't a dictionary applies only to the first entity
in `path`. Use `keep` to list the entities that should appear in the output.
Children of skipped levels are attached to the nearest kept ancestor.

## Recipes

### Top N items

```python
with pyeds.EDS("data.cdResult") as eds:
    
    top = list(eds.Read("ConsolidatedUnknownCompoundItem",
        properties = ["Name", "MolecularWeight", "RetentionTime", "MaxArea"],
        order = "MaxArea",
        desc = True,
        limit = 5))

for item in top:
    print(item.Name, round(item.MolecularWeight, 4), item.MaxArea)
```

### Paging through a large table

```python
with pyeds.EDS("data.cdResult") as eds:
    
    total = eds.Count("ConsolidatedUnknownCompoundItem")
    page_size = 250
    for offset in range(0, total, page_size):
        
        page = eds.Read("ConsolidatedUnknownCompoundItem",
            properties = ["MolecularWeight"],
            order = "ID",
            limit = page_size,
            offset = offset)
        
        weights = [item.MolecularWeight for item in page]
```

Generators already stream rows, so paging is only needed when you want to
process fixed-size batches.

### Export to CSV or pandas

```python
import csv

columns = ["Name", "ElementalCompositionFormula", "MolecularWeight", "RetentionTime", "MaxArea"]

with pyeds.EDS("data.cdResult") as eds, open("compounds.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["ID"] + columns)
    for item in eds.Read("ConsolidatedUnknownCompoundItem", properties=columns):
        writer.writerow([item.ID] + [item.GetValue(c) for c in columns])
```

```python
import pandas as pd

columns = ["Name", "MolecularWeight", "RetentionTime", "MaxArea"]

with pyeds.EDS("data.cdResult") as eds:
    rows = [{"ID": item.ID, **{c: item.GetValue(c) for c in columns}}
        for item in eds.Read("ConsolidatedUnknownCompoundItem", properties=columns)]

df = pd.DataFrame(rows)
```

Convert special values before exporting. For example, use `v.DisplayName` for
enums and `list(v)` for distribution maps; see [values.md](values.md).

### Per-file values

`Area` on compounds is a `DataDistributionValue` with one value per input file:

```python
with pyeds.EDS("data.cdResult") as eds:
    item = next(eds.Read("ConsolidatedUnknownCompoundItem", properties=["Name", "Area"], query="ID = 20"))
    for i, area in enumerate(item.Area):
        print(item.Area.GetBox(i).Name, area)
```

### Connected items

```python
with pyeds.EDS("data.cdResult") as eds:
    
    compound = next(eds.Read("ConsolidatedUnknownCompoundItem", query="Name = 'Caffeine'"))

    hits = list(eds.ReadConnected("MzCloud2SearchResultItem", compound, exclude=["MolStructure"]))
    for hit in hits:
        print(hit.Name, hit.MzLibraryMatchFactor, hit.MatchTypeProperty.DisplayName)   # connection properties

    n = eds.CountConnections("ConsolidatedUnknownCompoundItem", "MzCloud2SearchResultItem")
```

### Hierarchies

```python
with pyeds.EDS("data.cdResult") as eds:
    
    path = ["ConsolidatedUnknownCompoundItem", "UnknownCompoundInstanceItem", "UnknownCompoundIonInstanceItem", "ChromatogramPeakItem"]
    
    compounds = list(eds.ReadHierarchy(path,
        queries = {"ConsolidatedUnknownCompoundItem": "Name = 'Caffeine'"},
        excludes = {"ChromatogramPeakItem": ["PeakModel"]}))

    for compound in compounds:
        for per_file in compound.Children:
            for feature in per_file.Children:
                for peak in feature.Children:
                    print(per_file.FileID, feature.IonDescription, peak.ApexRT)

    # all peaks of the first compound, flattened (level 1 = direct children)
    peaks = list(compounds[0].GetFlatChildren(3))
```

To read only the bottom level of a path, list it in `keep`. The returned items
are then the bottom-level items themselves:

```python
with pyeds.EDS("data.cdResult") as eds:
    
    path = ["ConsolidatedUnknownCompoundItem", "BestHitIonInstanceItem", "MassSpectrumInfoItem"]
    
    infos = list(eds.ReadHierarchy(path,
        keep = ["MassSpectrumInfoItem"],
        queries = {"ConsolidatedUnknownCompoundItem": "ID = 1"},
        properties = {"ConsolidatedUnknownCompoundItem": [], "BestHitIonInstanceItem": []}))
```

### Starting from an existing item

```python
with pyeds.EDS("data.cdResult") as eds:
    compound = next(eds.Read("ConsolidatedUnknownCompoundItem", query="ID = 20"))
    per_file = list(eds.ReadHierarchy(["UnknownCompoundInstanceItem", "UnknownCompoundIonInstanceItem"], parent=compound))
```

With `parent=`, the first path entity must be connected to the parent's entity.

### Reading by IDs

```python
with pyeds.EDS("data.cdResult") as eds:
    ids = [item.IDs for item in eds.Read("MassSpectrumInfoItem", query="MSOrder = 2", limit=3)]
    spectra = list(eds.ReadMany("MassSpectrumItem", ids))
```

`ReadMany` accepts ID tuples (for example `item.IDs`) or items. The ID values
must follow the order of `DataType.IDColumns`. Use it for unlinked tables
(spectra) or for items from another `EDS` (`.pdResultDetails`).

### Finding a path between entities

```python
with pyeds.EDS("data.cdResult") as eds:
    print(eds.GetPath("ConsolidatedUnknownCompoundItem", "XicTraceItem"))
    print(eds.GetPath("ConsolidatedUnknownCompoundItem", "XicTraceItem", via=["UnknownCompoundIonInstanceItem"]))
```

Always print and review the path before you use it. When several shortest paths
exist, the one returned is arbitrary. In the sample file, the first call goes
through `MissingCompoundIonInstanceItem` (Filled Gaps), which is rarely what
you want. The `via` call returns the detected-feature route instead.

## Query language

The query language is a small, safe subset of SQL `WHERE` syntax. PyEDS
validates every query and maps property names to the real columns.

| Element | Syntax |
| --- | --- |
| Column | `MaxArea`, or quoted `'Area (Max.)'` (display names, names with spaces or brackets) |
| Value | number (`5`, `-1.5e3`) or quoted text (`'Caffeine'`) |
| Comparison | `=`, `!=`, `<`, `<=`, `>`, `>=` |
| Pattern | `LIKE '%ine'`, `NOT LIKE 'PEG%'` (`%` matches any sequence, `_` matches one character; case-insensitive) |
| Set | `ID IN (1, 2, 3)`, `Name NOT IN ('A', 'B')` |
| Flags | `BestHitType CONTAINS 2`, `BestHitType NOT CONTAINS 2` |
| Null | `IS NULL`, `IS NOT NULL` |
| Logic | `AND`, `OR`, `( ... )` |
| Tail | `ORDER BY col [ASC/DESC], col2 ...`, `LIMIT n`, `OFFSET m` (in this order, at the end) |

Rules and limits:

- Keywords must be UPPERCASE. `and`, `like` and similar raise
  `ValueError: Query syntax error!`.
- Unquoted names may contain only `A-Z a-z 0-9 _`.
- Quoted text may contain only letters, digits, whitespace and
  `- _ % . ( ) [ ] + # / :`. There is no escaping. Commas, apostrophes, quotes,
  `;`, `=`, `>` and non-ASCII characters (for example Greek letters or the
  Unicode minus sign) can't be used inside values. Filter such values in Python:
  ```python
  with pyeds.EDS("data.cdResult") as eds:
      items = [i for i in eds.Read("ConsolidatedUnknownCompoundItem", properties=["Name"])
          if i.Name and "," in i.Name]
  ```
- Unknown names raise `KeyError("Unknown column in query!")`.
- Booleans: `Checked = 1`. Enums: integer values (`MSOrder = 2`,
  `Polarity = 1`). Look up the values with `item.MSOrder.Type.Elements` or in
  `Summary`. Equality remains exact. For flag membership, use
  `BestHitType CONTAINS 2` or `BestHitType NOT CONTAINS 2`. A combined mask
  requires all its bits; the negated operator matches when any required bit is
  missing. A zero mask means equality with zero, and its negation means nonzero.
  NULL values match neither operator unless explicitly included with `IS NULL`.
  Masks must be signed 64-bit integers; flag display names are not accepted.
- Per-file maps (`Area`, `Tags`) and binary columns (`Spectrum`, `Trace`, ...)
  can't be filtered in queries.
- For `ReadConnected` and `ReadHierarchy`, the queries can also use connection
  properties, for example `MzLibraryMatchFactor > 90`.
- For reads, `ORDER BY`, `LIMIT` and `OFFSET` inside the query override the
  `order`, `desc`, `limit` and `offset` arguments.
- For `Count` and `CountConnections`, `ORDER BY`, `LIMIT` and `OFFSET` clauses
  in `query` are ignored. Only filtering conditions affect the count, so a read
  query can be reused directly. Omit `query` to count all items or connections.
  The complete query must still have valid syntax.
- Double quotes work the same way as single quotes.

Query examples (sorting and paging are ignored when counting):

```python
queries = [
    "MaxArea > 1e8 AND (RetentionTime < 2 OR RetentionTime > 4.5)",
    "'RT [min]' > 3.8 AND 'Calc. MW' < 400",
    "Name LIKE '%caff%'",
    "Name IS NOT NULL AND Name != '' ORDER BY MaxArea DESC LIMIT 5 OFFSET 10",
    "ID IN (1, 5, 20)",
]

with pyeds.EDS("data.cdResult") as eds:
    for q in queries:
        print(q, "->", eds.Count("ConsolidatedUnknownCompoundItem", query=q))
```

## EntityItem reference

| Member | Description |
| --- | --- |
| `item.X`, `item["X"]` | Converted value of property `X` (real or display name). Raises `KeyError` if missing. |
| `GetValue(name, default=None)` | Converted value or `default`. |
| `GetProperty(name)` | `PropertyValue` with `.Value`, `.RawValue` and `.Type` (`PropertyColumn`). |
| `GetProperties(data_purpose=None)` | All `PropertyValue`s, optionally filtered by data purpose. |
| `Properties` | Tuple of all `PropertyValue`s. |
| `HasProperty(name)` | `True` if the property was read. |
| `IDs` | Tuple of ID values in `Type.IDColumns` order. |
| `Type` | `DataType` of the item. |
| `Connection` | `DataTypeConnection` through which the item was read, or `None`. |
| `Children` | Child items from `ReadHierarchy`. |
| `GetFlatChildren(level=1)` | All descendants at the given depth. |
| `AddValue(...)` | Adds a display-only value for Review; see [review.md](review.md). |
| `Check`, `Tag`, `Tagged`, `ClearTags` | See [editing.md](editing.md). |

## Performance checklist

1. Filter, sort and limit in the database (`query`, `order`, `limit`).
2. Restrict columns with `properties` or skip heavy ones with `exclude`.
3. Use `properties=[]` for IDs-only reads, or `properties={level: []}` in
   `ReadHierarchy`. Skipped intermediate levels use this selection automatically.
4. Prefer `Count` to `len(list(Read(...)))`.
5. Use one `ReadHierarchy` call instead of many `ReadConnected` calls in a loop.
6. Batch `ReadMany` and avoid calling it one ID at a time.
7. Process the generators in a stream when you don't need to keep the items.
