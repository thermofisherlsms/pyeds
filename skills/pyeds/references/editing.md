# Editing data with `pyeds.EDS`

Checking items and assigning tags are the **only** data modifications this
skill supports. Everything else in a result file is read-only.

## Allowed API

| API | Purpose |
| --- | --- |
| `item.Checked` | Current checked state (`bool`). |
| `item.Check(value=True)` | Sets the checked state in memory. |
| `item.Tags` | `DataDistributionValue` of `True`/`None` per tag slot, or `None` if no tag is set. |
| `item.Tagged(index)` | `True` if the tag at `index` (zero-based) is set. |
| `item.Tag(index, value=True)` | Sets or clears one tag in memory. |
| `item.ClearTags()` | Clears all tags in memory. |
| `eds.Backup(result=True, view=True)` | Creates `<file>_YYYY-MM-DD_HH-MM-SS.bak` copies next to the originals (also available as `eds.Report.Backup`). |
| `eds.Update(items, properties=["Checked", "Tags"])` | Saves the in-memory checks and tags. Commits immediately. |
| `eds.UpdateTagSettings(index, name=None, description=None, color=None, visible=None, persist=True)` | Renames, recolors, shows or hides a tag slot. |

## Workflow

1. Read the items **including** `Checked` and/or `Tags`. If you pass a
   `properties` filter, list them in it.
2. Change the state with `Check`, `Tag` or `ClearTags`.
3. Keep only items with at least one dirty property from the explicit list of
   properties you intend to save. Skip backup and `Update` when none changed.
4. Back up (`eds.Backup()`) or work on a copy of both the result and the view
   file.
5. Save the changed items with an explicit property list, inside the same
   `with pyeds.EDS(...)` block. Include only properties you read and intend to
   change, for example `properties=["Checked", "Tags"]`.

```python
import pyeds

with pyeds.EDS("data.cdResult") as eds:

    # 1) read
    items = list(eds.Read("ConsolidatedUnknownCompoundItem",
        query = "MaxArea > 1e9",
        properties = ["Name", "MaxArea", "Checked", "Tags"]))

    # 2) modify in memory
    for item in items:
        item.Check(True)
        item.Tag(0, True)       # first tag slot
        item.Tag(2, False)      # clear third tag slot

    # 3) select changed items
    properties = ["Checked", "Tags"]
    changed_items = [item for item in items
        if any(item.GetProperty(name).IsDirty for name in properties)]

    # 4) back up, 5) persist
    if changed_items:
        eds.Backup()
        eds.Update(changed_items, properties=properties)

    # verify
    checked = eds.Count("ConsolidatedUnknownCompoundItem", query="Checked = 1")
```

### Tagging connected items

Items read with `ReadConnected` or `ReadHierarchy` can be tagged the same way.
Pass items of **one entity type** per `Update` call. Deduplicate them by `IDs`,
because the same child can be connected to several parents:

```python
with pyeds.EDS("data.cdResult") as eds:
    
    compounds = list(eds.ReadHierarchy(
        ["ConsolidatedUnknownCompoundItem", "MzCloud2SearchResultItem"],
        queries = {"ConsolidatedUnknownCompoundItem": "Name = 'Caffeine'", "MzCloud2SearchResultItem": "MzLibraryMatchFactor > 90"},
        properties = {"ConsolidatedUnknownCompoundItem": ["Name", "Checked", "Tags"], "MzCloud2SearchResultItem": ["Name", "Checked"]}))

    hits = {hit.IDs: hit for compound in compounds for hit in compound.Children}.values()
    for compound in compounds:
        compound.Tag(1, True)
    for hit in hits:
        hit.Check(True)

    changed_compounds = [item for item in compounds if item.GetProperty("Tags").IsDirty]
    changed_hits = [item for item in hits if item.GetProperty("Checked").IsDirty]

    if changed_compounds or changed_hits:
        eds.Backup()
        if changed_compounds:
            eds.Update(changed_compounds, properties=["Tags"])
        if changed_hits:
            eds.Update(changed_hits, properties=["Checked"])
```

## Tag slots

Tag slots are defined by the distribution map whose `SemanticTerms` is
`"ResultItemDataPurpose/Tags"`:

```python
with pyeds.EDS("data.cdResult") as eds:
    tags_map = next(m for m in eds.Report.DataDistributionMaps if m.SemanticTerms == "ResultItemDataPurpose/Tags")
    for i, box in enumerate(tags_map.Boxes):
        print(i, box.Name, box.ColorRGBA, box.ExtendedData.get("EntityItemTagVisibility"))
```

To rename or recolor a slot, or to show it:

```python
with pyeds.EDS("data.cdResult") as eds:
    eds.Backup()
    eds.UpdateTagSettings(0, name="Reviewed", description="Manually reviewed", color=(0, 160, 0, 255), visible=True)
```

- `color` is an RGB or RGBA tuple with values from 0 to 255.
- With `persist=False`, the change is made in memory only (for the current
  session, for example a Review).
- Setting a tag on an item doesn't make a hidden slot visible. Use
  `visible=True` for that.

## Rules and errors

- Never change other values and never write to result files by any other route
  (generic setters, internal or underscore methods, raw SQL or SQLite access),
  even if the library code seems to allow it. Use display-only
  `item.AddValue(...)` in Review, export elsewhere, or a Scripting Node that
  returns new tables or columns to Discoverer.
- `Check`, `Tag`, `Tagged` and `ClearTags` raise `ValueError("... is not
  checkable/taggable!")` if the item has no `Checked` or `Tags` property. Either
  the property wasn't read or the entity doesn't support it. Check loaded
  properties with `item.HasProperty("Tags")` or `item.HasProperty("Checked")`
  before calling the corresponding methods.
- `Update` raises `ValueError` if the items aren't all of the same entity type,
  if a property isn't one of the item's real properties, if IDs are missing or
  not unique (deduplicate connected items first), or if the view file is missing
  (`Checked` and `Tags` are stored in `<file>View`).
- `Update` saves immediately, and there's no undo. Restore from the `.bak` files
  if needed.
- Close the result in Compound Discoverer or Proteome Discoverer before you
  save, and reopen it afterwards to see the changes.
