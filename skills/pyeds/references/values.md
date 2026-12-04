# Value types

PyEDS converts raw database values in three steps. First the base type
(`Int`, `Double`, `String`, `Boolean`, `Binary`, ...) is applied, then the
special type (`Enum`, `DataDistribution`), and finally a value converter
registered for the column's value-type GUID or data purpose (spectra, traces,
peak models and so on). `item.GetProperty(name).RawValue` returns the stored
value before conversion.

## Enums: `EnumValue`

```python
import pyeds

with pyeds.EDS("data.cdResult") as eds:
    info = next(eds.Read("MassSpectrumInfoItem", properties=["MSOrder", "Polarity"], limit=1))

v = info.MSOrder
print(v.Value, v.DisplayName, str(v))              # 1 MS1 MS1
print(v == 1, v == "MS1")                          # True True (compare by int or display name)
print([(e.Value, e.DisplayName) for e in v.Type.Elements])   # all possible values
```

- `v.Value` is the integer value, and `v.DisplayName` (or `str(v)`) is the text.
- `v.Elements` holds the elements contained in this value, which can be several
  for flags enums. `v.Type.Elements` holds all defined elements.
- `v.Type.IsFlagsEnum` tells you whether the enum is a flags enum. For flags,
  `v.Contains(x)` or `x in v` tests one flag.
- In queries, use the integer value: `MSOrder = 2`. Equality remains exact.
  For flags, `BestHitType CONTAINS 2` tests inclusion of all mask bits and
  `NOT CONTAINS` negates it. A zero mask matches only zero. Use signed 64-bit
  integer masks; NULL values match neither operator.

## Distribution maps: `DataDistributionValue`

These are per-box values such as per-file areas (`Area`), group values and
`Tags`.

```python
with pyeds.EDS("data.cdResult") as eds:
    item = next(eds.Read("ConsolidatedUnknownCompoundItem", properties=["Area"], query="ID = 20"))

area = item.Area
print(len(area), list(area), area[0], area.Values)

for i, value in enumerate(area):
    box = area.GetBox(i)             # DataDistributionBox: Name, Description, Index, Color, ColorRGBA
    level = area.GetLevel(i)         # DataDistributionLevel bin for the value (Name, Color), or None
    print(box.Name, value, level.Name if level else None)
```

- `area.Type` is the `DataDistributionMap` definition, with `Boxes`, `Levels`,
  `GetBox(i)`, `SemanticTerms` and so on.
- Box names of per-file maps correspond to the input files, for example
  `Urine_0-3_GSH_PhII_01.raw (F1)`.
- A whole map may be `None`, and single box values may be `None` too.
- Maps can't be used in queries.

## Mass spectra: `MassSpectrum`

Spectrum payloads are in `MassSpectrumItem.Spectrum`. In CD 3.3.3 and later,
read them with `ReadMany`; see [reading.md](reading.md).

```python
with pyeds.EDS("data.cdResult") as eds:
    ids = [i.IDs for i in eds.Read("MassSpectrumInfoItem", query="MSOrder = 2", limit=1)]
    spectrum = next(eds.ReadMany("MassSpectrumItem", ids)).Spectrum

print(spectrum.Header.RetentionTime, spectrum.Header.ScanNumber, spectrum.Header.FileID)
print(spectrum.Event.MSOrder, spectrum.Event.Polarity, spectrum.Event.MassAnalyzer, spectrum.Event.ActivationTypes)

if spectrum.Precursor:
    print(spectrum.Precursor.IsolationMass, spectrum.Precursor.Charge)

mz = [c.MZ for c in spectrum.Centroids]
intensity = [c.Intensity for c in spectrum.Centroids]
base_peak = max(spectrum.Centroids, key=lambda c: c.Intensity)
```

| Part | Members |
| --- | --- |
| `Header` | `RetentionTime`, `ScanNumber`, `MasterScanNumber`, `FileID`, `SpectrumID`, `InstrumentName`, `LowPosition`, `HighPosition`, `BasePeakPosition`, `BasePeakIntensity`, `TotalIntensity`, ... |
| `Event` | `MSOrder`, `Polarity`, `MassAnalyzer`, `ScanType`, `IonizationSource`, `ActivationTypes`, `ActivationEnergies`, `IsolationMass`, `IsolationWidth`, `ResolutionAtMass200`, `CompensationVoltage`, ... |
| `Precursor` (or `None`) | `IsolationMass`, `MonoisotopicPeakCentroids`, `Charge`, `Intensity`, `SinglyChargedMass`, `PercentIsolationInterference`, `IonInjectTime`, ... |
| `Centroids` | Tuple of `Centroid` (`MZ`, `Intensity`, `SN`, `Charge`, `Resolution`). |
| `Profile` | Profile points. Empty if no profile was stored. |

Attributes of `Header`, `Event` and `Precursor` can also be read directly from
the spectrum, for example `spectrum.RetentionTime` or `spectrum.MSOrder`.

## XIC traces: tuple of `TracePoint`

```python
with pyeds.EDS("data.cdResult") as eds:
    trace = next(eds.Read("XicTraceItem", limit=1)).Trace

rts = [p.RT for p in trace]
intensities = [p.Intensity for p in trace]
apex = max(trace, key=lambda p: p.Intensity)
```

`TracePoint` has `RT` (minutes), `Intensity`, `Noise`, `Mass` and `SpectrumID`.

## Chromatographic peaks: `PeakModel`

```python
with pyeds.EDS("data.cdResult") as eds:
    peak = next(eds.Read("ChromatogramPeakItem", limit=1))

model = peak.PeakModel   # GaussianPeakModel, PPDPeakModel, InterpolatedPeakModel, PycoPeakModel, ...
print(model.MODEL, model.ApexRT, model.LeftRT, model.RightRT, model.LeftBaseline, model.RightBaseline)
```

- Common members: `ApexRT`, `LeftRT`, `RightRT`, `LeftBaseline`,
  `RightBaseline`, `Profile`, `GetIntensityAtRT(rt)`,
  `GetBaselineAtRT(rt)` and `GetFullIntensityAtRT(rt)`.
- `PycoPeakModel` has no stored shape (`FWHM` and `Method` only). It needs a
  trace before `GetIntensityAtRT` works:
  `model.SetTrace(trace_item.Trace)`. Use the `XicTraceItem` connected to the
  same feature. Review image converters do this automatically.
- `ChromatogramPeakItem` also exposes plain `ApexRT`, `LeftRT` and `RightRT`
  columns. Use `exclude=["PeakModel"]` if you don't need the model.

## Isotope patterns: `IsotopePattern`

```python
with pyeds.EDS("data.cdResult") as eds:
    item = next(eds.Read("MatchedPatternItem", limit=1))

pattern = item.IsotopePattern
print(pattern.Header.MonoisotopicMass, pattern.Header.Charge, pattern.Header.Resolution)
print([(round(c.MZ, 4), c.Intensity) for c in pattern.Centroids])
```

`Header` members are `MonoisotopicMass`, `Charge`, `Resolution`, `Separation`,
`Correlation`, `Goodness`, `TotalError`, `IsReliable` and `PatternID`.

## Structures

`MolStructure` (display name `Structure`) is converted into a MOL block string.
To work with it in RDKit:

```python
from rdkit import Chem

with pyeds.EDS("data.cdResult") as eds:
    hit = next(eds.Read("MzCloud2SearchResultItem", properties=["Name", "MolStructure"], limit=1))

mol = Chem.MolFromMolBlock(hit.MolStructure)
```

Many entities also store `SMILES`, `InChI` and `InChIKey` as plain strings.

## Other

- Base types: `Int`/`Int64` become `int`, `Double` becomes `float`, `String`
  becomes `str` and `Boolean` becomes `bool`.
- Columns with the date-time value type are converted to `datetime`.
- Some binary columns are arrays and are converted to tuples of numbers.
- `None` means that no value is stored.

## Custom value converters

Use a custom converter to change how a column is decoded, for example to show
retention times in seconds. Register it by data purpose (or by value-type
GUID) **before** you create `EDS` or `Report`. Registration is global for the
Python process.

```python
import pyeds

@pyeds.report.register("ResultItemDataPurpose/RetentionTime")
class RTInSeconds(pyeds.report.ValueConverter):
    def Convert(self, value):
        return None if value is None else value * 60

with pyeds.EDS("data.cdResult") as eds:
    item = next(eds.Read("ConsolidatedUnknownCompoundItem", properties=["RetentionTime"], limit=1))
    prop = item.GetProperty("RetentionTime")
    print(prop.Value, prop.RawValue)     # seconds, minutes
```

Converters only change how values are presented in Python. Implement only
`Convert`.
