"""
Read-only schema inspector for Thermo Discoverer result files using pyeds.

Usage:
    python inspection.py FILE                       list entities with ID columns and item counts
    python inspection.py FILE -e ENTITY             list columns and connections of an entity
    python inspection.py FILE -e ENTITY -s [N]      same plus N sample rows (default 3)
    python inspection.py FILE -p FROM TO [VIA ...]  show a schema path between entities
    python inspection.py FILE -w                    list workflows, nodes and parameters
    python inspection.py FILE --enums               list enum types and their values
    python inspection.py FILE --maps                list distribution maps and their boxes

Entity names may be given as real names or display names.
"""

import argparse
import os
import sys

import pyeds


HEAVY_TYPES = ("Binary",)


def _type_name(col):
    """Gets readable column type."""
    
    name = col.CustomDataType.Name if col.CustomDataType else "?"
    if col.SpecialValueTypeName:
        name += "/" + col.SpecialValueTypeName
    if col.ValueTypeConverter is not None:
        name += "/" + col.ValueTypeConverter.__class__.__name__.replace("Converter", "")
    return name


def _print_table(rows, header):
    """Prints simple aligned table."""
    
    rows = [tuple("" if v is None else str(v) for v in r) for r in rows]
    widths = [max(len(h), *(len(r[i]) for r in rows)) if rows else len(h) for i, h in enumerate(header)]
    print("  ".join(h.ljust(w) for h, w in zip(header, widths)))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)))


def _format_value(value, limit=40):
    """Gets short value representation."""
    
    text = str(value).replace("\n", " ").replace("\r", " ").replace("\t", " ")
    return text if len(text) <= limit else text[:limit-3] + "..."


def list_entities(eds):
    """Lists all entities."""
    
    rows = []
    for dt in sorted(eds.Report.DataTypes, key=lambda d: d.Name):
        if not dt.IsAvailable:
            continue
        try:
            count = eds.Count(dt.Name)
        except Exception:
            count = "?"
        rows.append((dt.Name, dt.DisplayName, ",".join(c.ColumnName for c in dt.IDColumns), count))
    
    _print_table(rows, ("Name", "DisplayName", "IDColumns", "Count"))


def show_entity(eds, entity, samples=0):
    """Shows entity columns and connections."""
    
    dt = eds.Report.GetDataType(entity)
    
    print(f"Entity: {dt.Name} | {dt.DisplayName}")
    print(f"IDs: {', '.join(c.ColumnName for c in dt.IDColumns)}")
    print(f"Count: {eds.Count(dt.Name)}")
    print()
    
    rows = []
    for col in dt.Columns:
        flags = []
        if col.IsIDColumn:
            flags.append("ID")
        if col.IsInViewFile:
            flags.append("view")
        available = bool(dt.IsAvailable and col.IsAvailable)
        rows.append((col.ColumnName, col.DisplayName, _type_name(col), col.DataPurpose or "", available, ",".join(flags)))
    
    _print_table(rows, ("Column", "DisplayName", "Type", "DataPurpose", "Available", "Flags"))
    print()
    
    rows = []
    for conn in dt.Connections:
        other = conn.DataType2 if conn.DataType1 is dt else conn.DataType1
        props = [c.ColumnName for c in conn.Columns if not c.IsIDColumn]
        rows.append((other.Name, other.DisplayName, ", ".join(props)))
    
    print("Connections:")
    _print_table(sorted(rows), ("Entity", "DisplayName", "ConnectionProperties"))
    
    if not samples:
        return
    
    exclude = [c.ColumnName for c in dt.Columns if c.CustomDataType and c.CustomDataType.Name in HEAVY_TYPES and not c.SpecialValueTypeName]
    items = list(eds.Read(dt.Name, exclude=exclude, limit=samples))
    
    print()
    print(f"Sample rows (skipped heavy columns: {', '.join(exclude) or 'none'}):")
    for item in items:
        print()
        for prop in item.Properties:
            print(f"  {prop.Type.ColumnName:35} {_format_value(prop.Value)}")


def show_path(eds, names):
    """Shows schema path."""
    
    path = eds.GetPath(names[0], names[1], via=names[2:])
    if not path:
        print("No path found.")
        return
    
    print(" -> ".join(path))
    print(" -> ".join(eds.Report.GetDataType(n).DisplayName for n in path))


def show_workflows(eds):
    """Shows workflows."""
    
    for wf in eds.Report.Workflows:
        print(f"Workflow {wf.ID}: {wf.Name} | {wf.Type} | {wf.Software} | {wf.Date}")
        for node in wf.Nodes:
            parents = ",".join(map(str, node.ParentNodes or ()))
            print(f"  [{node.ID}] {node.DisplayName} (parents: {parents or '-'})")
            for param in node.Parameters:
                print(f"      {param.DisplayName} = {_format_value(param.DisplayValue, 80)}")
        print()


def show_enums(eds):
    """Shows enums."""
    
    for enum in sorted(eds.Report.EnumDataTypes, key=lambda e: e.Name or ""):
        flags = " (flags)" if enum.IsFlagsEnum else ""
        values = ", ".join(f"{e.Value}={e.DisplayName}" for e in enum.Elements)
        print(f"{enum.Name}{flags}: {values}")


def show_maps(eds):
    """Shows distribution maps."""
    
    for ddmap in eds.Report.DataDistributionMaps:
        print(f"{ddmap.Name} | {ddmap.SemanticTerms}")
        for i, box in enumerate(ddmap.Boxes):
            print(f"  [{i}] {box.Name}")


def main():
    """Runs the inspector."""
    
    parser = argparse.ArgumentParser(description="Read-only schema inspector for Discoverer result files.")
    parser.add_argument("file", help="path to .cdResult/.pdResult/.pdResultDetails file")
    parser.add_argument("-e", "--entity", help="entity to describe (real or display name)")
    parser.add_argument("-s", "--samples", nargs="?", type=int, const=3, default=0, help="number of sample rows for --entity")
    parser.add_argument("-p", "--path", nargs="+", metavar="ENTITY", help="FROM TO [VIA ...]")
    parser.add_argument("-w", "--workflows", action="store_true", help="show workflows")
    parser.add_argument("--enums", action="store_true", help="show enums")
    parser.add_argument("--maps", action="store_true", help="show distribution maps")
    args = parser.parse_args()
    
    if not os.path.exists(args.file):
        parser.error(f"file not found: {args.file}")
    
    if args.path and len(args.path) < 2:
        parser.error("--path requires at least FROM and TO")
    
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    
    with pyeds.EDS(args.file) as eds:
        
        for name in ([args.entity] if args.entity else []) + (args.path or []):
            if not eds.HasEntity(name):
                print(f"Unknown entity: '{name}'. Run without options to list entities.", file=sys.stderr)
                sys.exit(1)
        
        if args.entity:
            show_entity(eds, args.entity, args.samples)
        elif args.path:
            show_path(eds, args.path)
        elif args.workflows:
            show_workflows(eds)
        elif args.enums:
            show_enums(eds)
        elif args.maps:
            show_maps(eds)
        else:
            list_entities(eds)


if __name__ == "__main__":
    main()
