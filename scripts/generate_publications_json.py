#!/usr/bin/env python3
"""Generate JSON and JSON-LD bibliography exports from publications.csv."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from datetime import date
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate data/publications.json from publications.csv."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root (default: inferred from this script).",
    )
    return parser.parse_args()


def main() -> int:
    root = parse_args().root.resolve()
    csv_path = root / "data" / "publications.csv"
    json_path = root / "data" / "publications.json"
    jsonld_path = root / "data" / "publications.jsonld"
    manifest_path = root / "data" / "manifest.json"

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        rows = [
            {field: (row.get(field, "").strip() or None) for field in fields}
            for row in reader
        ]

    # Registry is authoritative; refuse to generate stale or conflicting projections.
    links_path = root / "data" / "openalex-links.csv"
    with links_path.open(encoding="utf-8-sig", newline="") as handle:
        links = list(csv.DictReader(handle))
    mapping = {r["local_id"]: r["openalex_work_id"] for r in links}
    if (len(mapping) != len(links) or len(set(mapping.values())) != len(links)
            or any(r["link_status"] not in {"VERIFIED_REPORT", "VERIFIED_API"}
                   or not re.fullmatch(r"W[0-9]+", r["openalex_work_id"]) for r in links)):
        raise ValueError("Invalid OpenAlex crosswalk")
    if not set(mapping).issubset({r["id"] for r in rows}):
        raise ValueError("OpenAlex registry contains unknown publication IDs")
    for row in rows:
        if (row.get("openalex_work_id") or "") != mapping.get(row["id"], ""):
            raise ValueError("Synchronize CSV OpenAlex projection with registry before generating: " + row["id"])
    prior = json.loads(jsonld_path.read_text(encoding="utf-8")) if jsonld_path.exists() else {"@graph": []}
    previous = {n["@id"]: n for n in prior["@graph"]}
    payload = {
        "name": "Open Data of the Digital Scholarly Corpus of Miloš Timotijević",
        "alternateName": "Отворени подаци дигиталног научног корпуса Милоша Тимотијевића",
        "description": "Machine-readable export of all bibliography records, including checked and draft records; consult each record status.",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "source": "https://milos-timotijevic.github.io/data/publications.csv",
        "dateModified": date.today().isoformat(),
        "recordCount": len(rows),
        "fields": fields,
        "records": rows,
    }

    json_path.parent.mkdir(parents=True, exist_ok=True)
    with json_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    print(f"Wrote {len(rows)} records to {json_path}")

    type_map = {
        "article": "ScholarlyArticle",
        "book": "Book",
        "book_chapter": "Chapter",
        "chapter": "Chapter",
        "catalogue": "Book",
        "book-review": "Review",
        "conference-paper": "ScholarlyArticle",
        "conference_abstract": "ScholarlyArticle",
        "conference_paper": "ScholarlyArticle",
    }

    graph = []
    work_ids = []
    for row in rows:
        landing_page = row.get("landing_page")
        work_id = (
            "https://milos-timotijevic.github.io/data/publications.jsonld#"
            f"{row['id']}"
        )
        work_ids.append({"@id": work_id})
        authors = [
            {"@type": "Person", "name": name.strip()}
            for name in (row.get("author_en") or row.get("author_sr") or "").split(";")
            if name.strip()
        ]
        node = {
            "@id": work_id,
            "@type": type_map.get(row.get("type"), "CreativeWork"),
            "identifier": row["id"],
            "name": row.get("title_en") or row.get("title_sr") or row["id"],
            "inLanguage": ["sr", "en"],
        }
        if row.get("title_sr") and row.get("title_en"):
            node["alternateName"] = row["title_sr"]
        if authors:
            node["author"] = authors
        if landing_page:
            node["url"] = landing_page
        if row.get("year"):
            node["datePublished"] = row["year"]
        if row.get("wikidata"):
            node["sameAs"] = f"https://www.wikidata.org/wiki/{row['wikidata']}"
        if row.get("cobiss"):
            node.setdefault("additionalType", "https://schema.org/CreativeWork")
        identifiers = []
        for property_id, key in (
            ("DOI work or edition", "doi_work_or_edition"),
            ("DOI landing page", "doi_landing_page"),
            ("DOI repository", "doi_repository"),
            ("COBISS.SR-ID", "cobiss"),
        ):
            if row.get(key):
                identifiers.append(
                    {
                        "@type": "PropertyValue",
                        "propertyID": property_id,
                        "value": row[key],
                    }
                )
        if identifiers:
            node["identifier"] = [row["id"], *identifiers]
        if row.get("zenodo"):
            node["isBasedOn"] = [
                {"@type": "CreativeWork", "url": url.strip()}
                for url in row["zenodo"].split(";")
                if url.strip()
            ]
        if row.get("cluster"):
            node["about"] = [
                {
                    "@id": "https://milos-timotijevic.github.io/knowledge-graph/"
                    f"research/{cluster.strip()}.html#cluster"
                }
                for cluster in row["cluster"].split(";")
                if cluster.strip()
            ]
        # Preserve curated extensions and confirmed local alias links in the existing export.
        old = previous.get(work_id, {})
        for key, value in old.items():
            if key not in node and key not in {"sameAs", "identifier"}:
                node[key] = value
        def as_list(value):
            return value if isinstance(value, list) else [] if value is None else [value]
        same = as_list(node.get("sameAs")) + [
            x for x in as_list(old.get("sameAs"))
            if isinstance(x, str) and not re.fullmatch(r"https://openalex.org/(?:works/)?W[0-9]+", x)
        ]
        same = list(dict.fromkeys(same))
        if row.get("openalex_work_id"):
            w = row["openalex_work_id"]
            same.append("https://openalex.org/" + w)
            node["identifier"] = as_list(node["identifier"]) + [
                {"@type": "PropertyValue", "propertyID": "OpenAlex", "value": w, "url": "https://openalex.org/" + w}
            ]
        if same:
            node["sameAs"] = list(dict.fromkeys(same))
        graph.append(node)

    dataset_id = "https://milos-timotijevic.github.io/data/publications.jsonld#dataset"
    jsonld_payload = {
        "@context": {
            "@vocab": "https://schema.org/",
            "schema": "https://schema.org/",
        },
        "@graph": [
            {
                "@id": dataset_id,
                "@type": "Dataset",
                "name": payload["name"],
                "alternateName": payload["alternateName"],
                "url": "https://milos-timotijevic.github.io/data/",
                "license": payload["license"],
                "dateModified": payload["dateModified"],
                "creator": {
                    "@type": "Person",
                    "@id": "https://milos-timotijevic.github.io/#person",
                    "name": "Miloš Timotijević",
                    "sameAs": "https://orcid.org/0000-0002-0457-6125"
                },
                "distribution": {
                    "@type": "DataDownload",
                    "encodingFormat": "application/ld+json",
                    "contentUrl": "https://milos-timotijevic.github.io/data/publications.jsonld",
                },
                "hasPart": work_ids,
            },
            *graph,
        ],
    }
    # Keep fixed dataset identity and extra curated dataset metadata.
    if dataset_id in previous:
        jsonld_payload["@graph"][0] = {**previous[dataset_id], **jsonld_payload["@graph"][0]}
    with jsonld_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(jsonld_payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    print(f"Wrote {len(graph)} Schema.org work nodes to {jsonld_path}")

    formats = {
        csv_path: "text/csv",
        root / "data" / "openalex-links.csv": "text/csv",
        root / "data" / "openalex-redirects.csv": "text/csv",
        json_path: "application/json",
        jsonld_path: "application/ld+json",
        root / "data" / "wikidata-items.csv": "text/csv",
        root / "data" / "doi-list.csv": "text/csv",
        root / "data" / "knowledge-graph.jsonld": "application/ld+json",
    }

    def record_count(path: Path) -> int:
        if path.suffix == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                return sum(1 for _ in csv.DictReader(handle))
        if path.name == "publications.json":
            with path.open("r", encoding="utf-8") as handle:
                return int(json.load(handle)["recordCount"])
        with path.open("r", encoding="utf-8") as handle:
            graph_payload = json.load(handle)
        graph = graph_payload.get("@graph", [])
        return len(graph) if isinstance(graph, list) else 0

    files = []
    for path, media_type in formats.items():
        content = path.read_bytes()
        files.append(
            {
                "path": f"data/{path.name}",
                "contentUrl": f"https://milos-timotijevic.github.io/data/{path.name}",
                "encodingFormat": media_type,
                "byteSize": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "recordCount": record_count(path),
            }
        )
    manifest = {
        "schemaVersion": 1,
        "name": "Integrity manifest for the machine-readable data exports",
        "dateModified": date.today().isoformat(),
        "algorithm": "SHA-256",
        "files": files,
    }
    with manifest_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(f"Wrote integrity metadata for {len(files)} files to {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
