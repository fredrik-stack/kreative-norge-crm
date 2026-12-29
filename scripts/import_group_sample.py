"""Extract selected actor groups offline. Run python -m scripts.import_group_sample IN OUT ID ..."""
import argparse
import io
import os
from pathlib import Path
import zipfile
from xml.sax.saxutils import escape

from crm.services.import_v2 import candidates, schema, sources


def workbook(tables):
    """Re-encode only selected cells. Never copy original shared strings or hidden content."""
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(sources.template())) as template, zipfile.ZipFile(
        output, "w", zipfile.ZIP_DEFLATED
    ) as out:
        for path in template.namelist():
            content = template.read(path)
            if path.startswith("xl/worksheets/"):
                sheet = list(schema.SHEETS)[int(path.split("sheet")[-1].split(".")[0])-1]
                headers, rows = tables[sheet]
                data = [headers] + [[row[key] for key in headers] for row in rows]
                xml = [f'<worksheet xmlns="{sources.NS["m"]}"><sheetData>']
                for number, values in enumerate(data, 1):
                    xml.append(f'<row r="{number}">')
                    for index, value in enumerate(values, 1):
                        text = escape(value).replace("\r", "&#13;")
                        xml.append(f'<c r="{sources._column(index)}{number}" t="inlineStr"><is>'
                                   f'<t xml:space="preserve">{text}</t></is></c>')
                    xml.append("</row>")
                content = "".join(xml + ["</sheetData></worksheet>"]).encode()
            out.writestr(path, content)
    return output.getvalue()


def extract(content, selected):
    src = sources.inspect(content, "XLSX")
    candidates.build(src, "PACKAGE", {})
    actors = set(selected)
    if not actors or len(actors) != len(selected) or "" in actors:
        raise ValueError("Choose distinct actor IDs")
    tables = src["sheets"]

    def rows(sheet, key, ids):
        return [r["values"] for r in tables[sheet]["rows"] if r["values"][key].strip() in ids]

    links = rows("KOBLINGER", "actor_source_id", actors)
    people = {r["person_source_id"].strip() for r in links}
    owners = {"actor": actors, "person": people}
    subset = {
        "AKTØRER": rows("AKTØRER", "actor_source_id", actors),
        "PERSONER": rows("PERSONER", "person_source_id", people),
        "KOBLINGER": links,
        "STEDER": [r["values"] for r in tables["STEDER"]["rows"] if
                   r["values"]["entity_source_id"].strip() in owners.get(r["values"]["entity_type"].strip(), ())],
    }
    if actors != {row["actor_source_id"].strip() for row in subset["AKTØRER"]}:
        raise ValueError("Unknown actor ID")
    data = workbook({key: (tables[key]["headers"], values) for key, values in subset.items()})
    reread = sources.inspect(data, "XLSX")
    if any([r["values"] for r in reread["sheets"][k]["rows"]] != subset[k] for k in subset):
        raise ValueError("Unexpected change in exported values")
    result = candidates.build(reread, "PACKAGE", {})
    if result["source_problems"] or any(c["problems"] for c in result["candidates"]):
        raise ValueError("Resolve source or reference problems before export")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args()
    result = extract(args.source.read_bytes(), args.ids)
    with open(args.output, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
        file.write(result)
