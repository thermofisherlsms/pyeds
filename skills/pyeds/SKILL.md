---
name: pyeds
description: Read, query, explore, present, check and tag results of Thermo Discoverer software (Compound Discoverer .cdResult, Proteome Discoverer .pdResult/.pdResultDetails) using the pyeds Python library, and write Discoverer Scripting Node scripts with pyeds.scripting. Use whenever code needs to open, inspect, filter, traverse, export, visualize, check or tag data in Discoverer result files.
---

# PyEDS skill

PyEDS gives typed access to Thermo Discoverer result files. The files are SQLite
databases with a self-describing schema made of *entities*, *properties* and
*connections*. PyEDS reads the schema, builds the queries, joins connection
tables and converts raw values (enums, per-file maps, spectra, traces, peak
models and so on) into Python objects.

## Tool map

| Need | Tool |
| --- | --- |
| Inspect schema and workflows in code | `pyeds.Report(path)` or `eds.Report` |
| Read data | `pyeds.EDS(path)` |
| Browse schema and workflows as HTML | `pyeds.Summary(path)` |
| Present data as HTML tables and plots | `pyeds.Review(eds)` |
| Check or tag items | `item.Check`, `item.Tag`, then `eds.Update` |
| Write a Scripting Node | `import pyeds.scripting` (`NodeArgs`, `Response`) |
| Custom value decoding | `@pyeds.report.register(tag)` |
| Custom HTML cell rendering | `@pyeds.review.register(tag)` |

Use a Python environment with this PyEDS library installed. The PyPI package
named `pyeds` is a different project. PyEDS requires Python 3.6+, NumPy and,
in the current library version, Matplotlib. `import pyeds` eagerly imports the
Review plotting module, so Matplotlib is required even for `EDS` or `Report`
metadata reads. The package currently declares only NumPy as an installation
dependency; if Matplotlib is missing, install it in the same Python environment
with `python -m pip install matplotlib`. RDKit (structure images) is optional.

Resolve bundled resources relative to the directory containing this installed
`SKILL.md`, independently of the current working directory. In commands below,
replace `<skill-dir>` with that absolute directory and `<result-file>` with the
absolute path to the user's result file. Example names such as `data.cdResult`
and `data.pdResult` stand for user-supplied files; no sample databases are bundled.

## Key concepts

- **Result files.** The main database is `*.cdResult` or `*.pdResult`. A
  companion `<file>View` file (for example `data.cdResultView`) stores view
  state such as `Checked` and `Tags`. Keep both files together when copying.
  Newer PD versions keep spectra in a separate `*.pdResultDetails` file, which
  you open with its own `pyeds.EDS`.
- **Entity (data type)** is a table, for example `ConsolidatedUnknownCompoundItem`
  (display name `Compounds`). **Property (column)** is a value, for example
  `MaxArea` (display name `Area (Max.)`). **Connection** is a link table between
  two entities, and it may carry its own properties (for example a match score).
- **Names.** Entities and properties accept their real name or their display
  name in every argument (`Read`, `query`, `order`, `properties`, `exclude`,
  `GetValue`, attribute access). Prefer real names in code, because display
  names are not guaranteed unique and can change between versions.
- **IDs** can be composite (for example `("WorkflowID", "ID")`). Use `item.IDs`
  (a tuple in ID-column order) to identify items. Don't assume `item.ID` alone
  is unique. ID columns are always read.
- **Lazy reads.** All `Read*` methods return generators. Consume them inside
  the `with pyeds.EDS(...)` block, using `list()` if you need the items later.
  Items stay usable after the file is closed.

## Golden rules

1. **Discover names; never guess them.** Schemas differ between CD and PD
   versions and between workflows. Run the bundled read-only inspector first:
   ```
   python "<skill-dir>/scripts/inspection.py" "<result-file>"                  # entities and counts
   python "<skill-dir>/scripts/inspection.py" "<result-file>" -e Compounds     # columns and connections
   python "<skill-dir>/scripts/inspection.py" "<result-file>" -e Compounds -s  # plus 3 sample rows
   python "<skill-dir>/scripts/inspection.py" "<result-file>" -p Compounds "XIC Traces"  # schema path
   python "<skill-dir>/scripts/inspection.py" "<result-file>" -w               # workflows and nodes
   python "<skill-dir>/scripts/inspection.py" "<result-file>" --enums          # enum values for queries
   ```
   For an interactive HTML overview, use `pyeds.Summary(path).ShowAll()`.
2. **Use context managers:** `with pyeds.EDS(path) as eds:`.
3. **Push work into the database.** Filter with `query`, sort with `order` and
   `desc`, and page with `limit` and `offset` instead of filtering in Python.
   `Count` and `CountConnections` apply only the filtering conditions in
   `query`; `ORDER BY`, `LIMIT` and `OFFSET` clauses are ignored when counting.
4. **Read only what you need.** Use `properties=[...]` (IDs are added
   automatically), `properties=[]` for IDs only, or `exclude=[...]` to skip
   heavy binary columns such as `Spectrum`, `Trace`, `PeakModel`, `MolStructure`
   and `IsotopePattern`.
   Omit `properties` or pass `None` to read all available properties.
5. **Treat files as read-only by default.** Only the dedicated checking and
   tagging methods may change data. See
   [Checks and tags](#checks-and-tags-the-only-supported-modifications).

## Core recipes

```python
import pyeds

with pyeds.EDS("data.cdResult") as eds:

    # count (optionally filtered; ORDER BY, LIMIT and OFFSET are ignored)
    n_all = eds.Count("ConsolidatedUnknownCompoundItem")
    n_named = eds.Count("ConsolidatedUnknownCompoundItem", query="Name IS NOT NULL AND Name != ''")

    # filtered, sorted and limited read of selected properties
    items = eds.Read("ConsolidatedUnknownCompoundItem",
        query = "RetentionTime > 3.8 AND RetentionTime < 4.1",
        properties = ["Name", "ElementalCompositionFormula", "MolecularWeight", "RetentionTime", "MaxArea"],
        order = "MaxArea",
        desc = True,
        limit = 10)

    for item in items:
        print(item.IDs, item.Name, item.ElementalCompositionFormula, item.RetentionTime, item.MaxArea)
```

To access values:

- `item.MaxArea` or `item["Area (Max.)"]` raise `KeyError` if the property is missing.
- `item.GetValue("MaxArea", default=None)` returns the default instead of raising.
- `item.HasProperty(name)` tests for a property.
- `item.GetProperty(name)` returns a `PropertyValue` with `.Value`, `.RawValue`
  (as stored) and `.Type` (the `PropertyColumn` metadata).
- `item.Properties` lists all properties, and `item.GetProperties(data_purpose)`
  filters them by data purpose.

### Connected items and hierarchies

`eds.HasConnection(a, b)` checks for a direct schema connection. It accepts real
or display names and returns `False` if either entity or the connection is missing.

```python
with pyeds.EDS("data.cdResult") as eds:

    # direct children of one parent; connection properties are merged into the child
    parent = next(eds.Read("ConsolidatedUnknownCompoundItem", query="ID = 20"))
    hits = eds.ReadConnected("MzCloud2SearchResultItem", parent,
        query = "MzLibraryMatchFactor > 90",
        order = "MzLibraryMatchFactor",
        desc = True)

    # multi-level tree; per-entity options are dicts keyed by entity name
    path = ["ConsolidatedUnknownCompoundItem", "BestHitIonInstanceItem", "MassSpectrumInfoItem"]
    compounds = eds.ReadHierarchy(path,
        keep = ["ConsolidatedUnknownCompoundItem", "MassSpectrumInfoItem"],  # skip the middle level in the output
        queries = {"BestHitIonInstanceItem": "BestHitType = 2", "MassSpectrumInfoItem": "MSOrder = 2"},  # exact enum values
        properties = {"ConsolidatedUnknownCompoundItem": ["Name", "MaxArea"], "BestHitIonInstanceItem": []},
        orders = {"ConsolidatedUnknownCompoundItem": "MaxArea"},
        descs = {"ConsolidatedUnknownCompoundItem": True},
        limits = {"ConsolidatedUnknownCompoundItem": 2})

    for compound in compounds:
        for info in compound.Children:
            print(compound.Name, info.MSOrder.DisplayName, info.RetentionTime)
```

Hierarchy notes:

- `limits` and the other per-level options apply **per parent**, not globally.
- A non-dict option value applies to the first entity in the path only.
- `parent=` starts the tree below an existing item.
- Use `properties={entity: []}` for IDs-only output at a level. Skipped
  intermediate levels use an IDs-only selection automatically.
- `item.Children`, `item.GetFlatChildren(level)` and `item.Connection` help you
  navigate the result.

### Data stored in unlinked tables (spectra)

Since CD 3.3.3, spectrum payloads live in `MassSpectrumItem`, which is not
linked to other entities. Read the linked `MassSpectrumInfoItem` first, then
fetch the payloads by their IDs:

```python
with pyeds.EDS("data.cdResult") as eds:
    infos = eds.Read("MassSpectrumInfoItem", query="MSOrder = 2", limit=5)
    ids = [info.IDs for info in infos]
    for spectrum_item in eds.ReadMany("MassSpectrumItem", ids):
        spectrum = spectrum_item.Spectrum
        print(spectrum.Header.RetentionTime, spectrum.Event.MSOrder, len(spectrum.Centroids))
```

For PD with a details file, read `ReadHierarchy(["PSMs", "MSnSpectrumInfo"])`
from the `.pdResult` EDS. Then call `ReadMany("MassSpectrumItem", ids)` on a
second `pyeds.EDS` opened on the matching `.pdResultDetails` file:

```python
import pyeds

with pyeds.EDS("data.pdResult") as results:
    infos = results.ReadHierarchy(["PSMs", "MSnSpectrumInfo"],
        keep = ["MSnSpectrumInfo"],
        properties = {"PSMs": [], "MSnSpectrumInfo": []},
        limits = {"PSMs": 5})
    ids = [info.IDs for info in infos]

with pyeds.EDS("data.pdResultDetails") as details:
    for item in details.ReadMany("MassSpectrumItem", ids, properties=["Spectrum"]):
        print(item.IDs, item.Spectrum)
```

## Query language (not real SQL)

- Comparisons: `= != < <= > >=`, `LIKE` and `NOT LIKE` (`%` and `_` wildcards,
  case-insensitive), `IN (...)`, `NOT IN (...)`, `IS NULL`, `IS NOT NULL`.
- Combine conditions with `AND`, `OR` and parentheses. **Keywords must be
  UPPERCASE.**
- Quote display names and text values that contain spaces, for example
  `'RT [min]' > 3.8` or `Name = 'Caffeine'`. Quoted text may contain only
  letters, digits, spaces and `-_%.()[]+#/:`. Commas, apostrophes and non-ASCII
  characters aren't allowed, so filter such values in Python instead.
- Read queries allow an optional tail: `ORDER BY MaxArea DESC, RetentionTime LIMIT 10 OFFSET 20`.
  If a read query contains `ORDER BY`, `LIMIT` or `OFFSET`, the matching keyword
  arguments are ignored.
- Booleans are `0` or `1` (`Checked = 1`). Enums use integer values
  (`MSOrder = 2`). Per-file maps (`Area`, `Tags`) and binary columns can't be
  filtered.
- Flags enums accept `CONTAINS` and `NOT CONTAINS` with signed 64-bit integer
  masks. `BestHitType CONTAINS 2` requires flag `2`; a combined mask requires
  all its bits. A zero mask matches only zero. NULL matches neither operator.
- Connection properties can be used in `ReadConnected` and `ReadHierarchy`
  queries for the child entity.
- Syntax errors raise `ValueError`. Unknown column names raise `KeyError`.

## Value types (auto-converted)

| Column kind | Python value | Typical use |
| --- | --- | --- |
| Enum (`MSOrder`, `Polarity`, ...) | `EnumValue` | `v == 2`, `v == "MS2"`, `v.DisplayName`, `v.Value`, `v.Contains(x)` for flags |
| Per-file or per-box map (`Area`, `Tags`, ...) | `DataDistributionValue` | `v.Values`, `v[i]`, iteration, `v.GetBox(i).Name`, `v.GetLevel(i)` |
| `Spectrum` | `MassSpectrum` | `.Header`, `.Event`, `.Precursor`, `.Centroids`, `.Profile` |
| `Trace` | tuple of `TracePoint` | `p.RT`, `p.Intensity` |
| `PeakModel` | `PeakModel` subclass | `ApexRT`, `LeftRT`, `RightRT`, `GetIntensityAtRT(rt)` |
| `IsotopePattern` | `IsotopePattern` | `.Header` (`MonoisotopicMass`, `Charge`, ...), `.Centroids` |
| `MolStructure` (display `Structure`) | MOL block `str` | parse with RDKit |

Missing values are `None`. For details, see [references/values.md](references/values.md).

## Checks and tags (the only supported modifications)

Treat data in result files as read-only, except through these dedicated methods:

- `item.Check(value=True)` sets the checked state. Read it with `item.Checked`.
- `item.Tag(index, value=True)` sets or clears one tag (zero-based tag index).
  `item.Tagged(index)` reads a tag, and `item.ClearTags()` clears all tags.
- `eds.UpdateTagSettings(index, name=None, description=None, color=None, visible=None, persist=True)`
  renames, recolors, shows or hides a tag definition. Specify the color as an
  RGB or RGBA tuple with values from 0 to 255.
- `eds.Update(items, properties=["Checked", "Tags"])` saves checks and tags.
- `eds.Backup()` creates timestamped `.bak` copies of the result and view files.

```python
with pyeds.EDS("data.cdResult") as eds:
    
    items = list(eds.Read("ConsolidatedUnknownCompoundItem",
        query = "MaxArea > 1e9",
        properties = ["Name", "Checked", "Tags"]))   # Checked and Tags must be read before you can set them

    for item in items:
        item.Check(True)
        item.Tag(0, True)

    properties = ["Checked", "Tags"]
    changed_items = [item for item in items
        if any(item.GetProperty(name).IsDirty for name in properties)]

    if changed_items:
        eds.Backup()                                  # always back up before saving
        eds.Update(changed_items, properties=properties)  # commits immediately
```

Rules:

- Never modify any other value, and never write to result files by any other
  route (internal or underscore APIs, direct SQLite access and so on), even if
  the library source seems to allow it. If a user needs new or changed values,
  suggest one of these instead: display-only values through `item.AddValue(...)`
  in Review, export to another format, or a Scripting Node that returns new
  tables or columns to Discoverer.
- Always back up first (`eds.Backup()`), or work on a copy of both the result
  and view files. Pass an explicit `properties=["Checked", "Tags"]` to `Update`.
- Read the properties you intend to change. Before saving, retain only items
  with at least one dirty property from that explicit property list. Skip
  backup and `Update` when nothing changed.
- `Check` and `Tag` raise `ValueError` if the item doesn't have the `Checked` or
  `Tags` property, either because it wasn't read or because the entity doesn't
  support it. Use `item.HasProperty("Checked")` or `item.HasProperty("Tags")`
  to check the loaded item. Checks and tags are stored in the view file, so
  `Update` raises
  `ValueError` if that file is missing.
- `item.Tags` is `None` when no tag is set.
- Close the file in Compound Discoverer or Proteome Discoverer before writing.

For details, see [references/editing.md](references/editing.md).

## Known pitfalls

- `GetPath(from, to, via=[...])` returns *a* shortest path in the schema graph.
  That path isn't necessarily the scientifically meaningful one. For example,
  Compounds to XIC Traces goes through Filled Gaps in the sample file. Prefer
  explicit paths, and use `via` to disambiguate.
- `order=` accepts a single property name. For multi-column sorting, use
  `query="... ORDER BY A DESC, B"` in reads. `Count` and `CountConnections`
  ignore `ORDER BY`, `LIMIT` and `OFFSET` clauses when reusing a read query.
- `ReadMany` runs one query per ID. For large sets of simple IDs, prefer `Read`
  with `query="ID IN (...)"`.
- Register custom value converters **before** you create `EDS` or `Report`.
  Register custom cell converters before you create `Review`.
- `Review.Show()` finalizes an open report and opens its HTML in a browser.
  Create the report first with `with review:` and `Insert*` calls, or with
  explicit `Open()`/`Close()` calls. For HTML output only, omit `Review.Show()`.
  Use the `with Summary(...)` builder for Summary HTML without opening a
  browser. The `folder=` argument sets the output folder.
- On a Windows console, printing compound names can raise `UnicodeEncodeError`.
  Set `PYTHONIOENCODING=utf-8` or write to a UTF-8 file.

## References

- [references/reading.md](references/reading.md): the full `EDS` reading API, queries, hierarchies and performance.
- [references/schema.md](references/schema.md): `Report`, data types, columns, connections, workflows and `Summary`.
- [references/values.md](references/values.md): enums, distribution maps, spectra, traces, peaks, patterns and custom converters.
- [references/review.md](references/review.md): HTML reports, images, custom values and cell converters.
- [references/editing.md](references/editing.md): the checking and tagging workflow.
- [references/scripting.md](references/scripting.md): the Discoverer Scripting Node with `pyeds.scripting`.
