# HTML reports with `pyeds.Review`

`pyeds.Review` writes an HTML page (`index.html` + `styles.css` + images) with
tables of entity items, nested sections and plots. It's the quickest way to show
results to a human.

```python
import pyeds

eds = pyeds.EDS("data.cdResult")
review = pyeds.Review(eds, title="Top compounds", folder="review_out")

with eds, review:
    
    items = eds.Read("ConsolidatedUnknownCompoundItem",
        properties = ["Name", "ElementalCompositionFormula", "MolecularWeight", "RetentionTime", "MaxArea", "Area"],
        order = "MaxArea",
        desc = True,
        limit = 10)

    review.InsertHeader("Top 10 compounds by area")
    review.InsertItems(items, hide=["ID"], sortable=True)

review.Show()      # opens review_out/index.html in the default browser (optional)
```

- `Review(eds=None, title="Review", folder="review_data", clear=True)`. Pass the
  `EDS` so that converters needing data access work. With `clear=True`, images
  from previous runs in the folder are deleted. `index.html` and `styles.css`
  are always overwritten.
- Open the review with `with eds, review:` (or `Open()`/`Close()`). `Show()`
  only opens the browser, so skip it in headless or automated runs.

## Methods

| Method | Description |
| --- | --- |
| `InsertHeader(text)` | Header at the current section level. |
| `InsertItem(item, hide=(), hierarchy=False, header=False, sortable=False)` | Adds one row. A new table starts automatically when the entity type changes. |
| `InsertItems(items, hide=(), hierarchy=False, header=False, sortable=False)` | Adds many rows. |
| `Section()` | Context manager for a nested (indented) section. `OpenSection()` and `CloseSection()` do the same manually. |
| `InsertItemImage(item, converter=None, **kwargs)` | Renders an item as an image (spectrum or trace; requires matplotlib). |
| `InsertImage(image_data, format="svg")` | Inserts your own image data (SVG text or PNG/JPG bytes). |
| `InsertSpacer(height="2em")`, `InsertLine(height="1px", color="#aaa", style="solid")`, `InsertPageBreak()` | Layout helpers. |
| `CloseTable()` | Ends the current table explicitly. |

Arguments:

- `hide`: property names to leave out.
- `hierarchy=True`: also inserts `item.Children` recursively in nested
  sections. Use it with `ReadHierarchy`.
- `header`: `True` uses the entity display name, a string sets custom text.
- `sortable=True`: lets the reader sort the table by clicking the column
  headers. Avoid it for tables that are followed by child sections.

## Hierarchies

```python
eds = pyeds.EDS("data.cdResult")
review = pyeds.Review(eds, folder="review_out")

with eds, review:
    
    path = ["ConsolidatedUnknownCompoundItem", "UnknownCompoundInstanceItem", "UnknownCompoundIonInstanceItem", "ChromatogramPeakItem"]
    
    items = eds.ReadHierarchy(path,
        limits = {"ConsolidatedUnknownCompoundItem": 1},
        excludes = {"ChromatogramPeakItem": ["PeakModel"]})
    
    review.InsertItems(items, hierarchy=True, header=True)
```

To control the section layout, insert each compound and its children explicitly:

```python
import pyeds

eds = pyeds.EDS("data.cdResult")
review = pyeds.Review(eds, folder="review_sections")

with eds, review:
    
    path = ["ConsolidatedUnknownCompoundItem", "UnknownCompoundInstanceItem"]
    
    compounds = eds.ReadHierarchy(path,
        properties = {path[0]: ["Name"], path[1]: []},
        limits = {path[0]: 2, path[1]: 3})

    for compound in compounds:
        review.InsertHeader("Compound %s" % (compound.IDs,))
        review.InsertItem(compound, hide=["ID"])

        with review.Section():
            review.InsertHeader("Instances")
            review.InsertItems(compound.Children, header=True)
```

## Spectrum and trace images

Image converters are registered for `MassSpectrumItem` and `XicTraceItem`.
Matplotlib is required. If an image can't be rendered, an error icon is shown
instead of raising an exception.

```python
eds = pyeds.EDS("data.cdResult")
review = pyeds.Review(eds, folder="review_out")

with eds, review:

    # spectra (CD 3.3.3+: read info items, then payloads by IDs)
    path = ["ConsolidatedUnknownCompoundItem", "BestHitIonInstanceItem", "MassSpectrumInfoItem"]
    infos = eds.ReadHierarchy(path, keep=["MassSpectrumInfoItem"], queries={"ConsolidatedUnknownCompoundItem": "ID = 1"})
    
    for spectrum in eds.ReadMany("MassSpectrumItem", [i.IDs for i in infos]):
        review.InsertItem(spectrum, hide=["Spectrum"])
        review.InsertItemImage(spectrum, width=800, height=250, title="")

    # trace with detected peaks
    feature = next(eds.Read("UnknownCompoundIonInstanceItem", limit=1))
    traces = list(eds.ReadConnected("XicTraceItem", feature))
    peaks = list(eds.ReadConnected("ChromatogramPeakItem", feature))
    
    review.InsertItems(peaks, hide=["PeakModel"])
    review.InsertItemImage(traces[0], peaks=peaks)        # each peak drawn separately
    review.InsertItemImage(traces[0], peaks=[peaks])      # peaks combined into one shape
    
    left = min(p.LeftRT for p in peaks)
    right = max(p.RightRT for p in peaks)
    review.InsertItemImage(traces[0], peaks=peaks, zoom=(left - 0.25, right + 0.25))
```

Image options:

- Spectrum: `width=800`, `height=200`, `zoom=(min_mz, max_mz)`, `title`.
- XIC trace: `width=800`, `height=200`, `zoom=(min_rt, max_rt)`, `title`, `peaks`.

## Custom display-only values

`item.AddValue(value, name, position=None, align=None, template=None, converter=None)`
adds an extra column that exists only in memory for Review. It's never written
to the result file.

```python
eds = pyeds.EDS("data.cdResult")
review = pyeds.Review(eds, folder="review_out")

with eds, review:
    for item in eds.Read("ConsolidatedUnknownCompoundItem", properties=["Name", "MolecularWeight", "RetentionTime"], limit=5):
        item.AddValue(item.MolecularWeight + 1.007276, "MZ [M+H]", align=3, template="{:.5f}")
        review.InsertItem(item, hide=["ID"])
```

- `name` must be unique for the item. It's also the column header.
- `position` is the column order (default: last).
- `align` is 1 (left), 2 (center) or 3 (right).
- `template` is a Python format string.
- `converter` is a key of a registered review converter.

## Custom cell rendering

Review converters turn a property into HTML. They're looked up in this order:
grid-cell control GUID, `DataPurpose`, special type name (`Enum`,
`DataDistribution`, ...), value-type GUID, and finally the base type name.
Register custom converters before you create the `Review`.

```python
import re
import pyeds

@pyeds.review.register("ResultItemDataPurpose/ElementalCompositionFormula")
class FormulaSubscripts(pyeds.review.StringValueConverter):
    
    def Convert(self, prop, **kwargs):
        if prop.Value is None:
            return ""
        formula = prop.Value.replace(" ", "&nbsp;")
        return re.sub(r"(\d+)", r"<sub>\1</sub>", formula)

eds = pyeds.EDS("data.cdResult")
review = pyeds.Review(eds, folder="review_out")

with eds, review:
    review.InsertItems(eds.Read("ConsolidatedUnknownCompoundItem", properties=["Name", "ElementalCompositionFormula"], limit=5))
```

- `prop` is a `PropertyValue` (`prop.Value`, `prop.Type`). The converter can
  access the `EDS` through `self.EDS`.
- Override `GetCellClass(prop)` or `GetCellStyle(prop)` to style cells.
- For image cells, derive from `pyeds.review.ImageValueConverter`, set
  `IMAGE_FORMAT` and return the image data from `Convert`.
- Built-in converters already render formulas, delta masses, enums (with
  icons), distribution maps, check states, structures (with RDKit), web links,
  spectra and traces.
