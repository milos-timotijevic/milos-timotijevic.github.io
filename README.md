# Miloš Timotijević — Academic Profile and Research Knowledge Graph

A bilingual Serbian–English static academic website and historiography-based research infrastructure for local modernity, symbolic power, and social change in Serbia, Yugoslavia and Southeast Europe. The project connects scholarly publications, research themes, historical entities and source-based statements. It is an author-led research resource, not an institutional repository or a comprehensive historical register.

- [Academic profile](https://milos-timotijevic.github.io/)
- [Bibliography](https://milos-timotijevic.github.io/bibliography/)
- [Research knowledge graph](https://milos-timotijevic.github.io/knowledge-graph/)
- [Project description (English)](https://milos-timotijevic.github.io/knowledge-graph/about-digital-humanities-project.html) · [Serbian](https://milos-timotijevic.github.io/knowledge-graph/o-projektu-digitalne-humanistike.html)
- [Methodology](https://milos-timotijevic.github.io/knowledge-graph/method.html) · [Data dictionary](https://milos-timotijevic.github.io/data/data-dictionary.html)
- [Research data catalogue](https://milos-timotijevic.github.io/data/) · [Citation guidance](https://milos-timotijevic.github.io/citation/)

## Repository structure and research resources

| Location | Function |
| --- | --- |
| `index.html`, `bibliography/`, publication collections | Academic profile, bibliography and publication landing pages |
| `knowledge-graph/research/` | Research framework and seven thematic clusters |
| `knowledge-graph/entities/` | Scholarly presentation of entities and documented relations |
| `data/` | Catalogue, bibliographic exports, structural JSON-LD graph and dictionary |
| `data/entities/` | Entity registers, relation statements, predicate vocabulary and integrity manifest |
| `data/urban/` | Main urban research module: scientific documentation, edition history and first-edition distributions |
| `data/urban/v2/` | Expanded corpus and browser search within the same research module (2.0-rc4-supp1), approved for website publication. Formal SHACL validation deferred with author approval. |
| `data/1901/` | Source-attested historical lists; entries are not necessarily distinct identified persons |
| `data/heritage/ovcar-kablar-2024/` | Iconographic and personal-name indexes, occurrences and related heritage documentation |
| `citation/` | Citation guidance for individual resources |
| `scripts/`, `.github/workflows/` | Existing validation and maintenance utilities |

The entity presentation and its data landing page describe one dataset, not two independent graphs. Specialised modules have distinct units of analysis and identifiers. Catalogue membership and thematic links do not establish new historical relations or identity equivalences.

## Data scope, evidence and versions

The core `publications.csv` is the primary tabular register. Both `publications.json` and `publications.jsonld` cover all publication records, including `checked` and `draft` records. JSON retains the status field; use the CSV or JSON to filter by status rather than assuming JSON-LD membership signifies verification. A draft is a record requiring further work, not necessarily an unpublished publication.

### OpenAlex publication identities

The verified crosswalk is `data/openalex-links.csv`; `publications.csv` carries its synchronized `openalex_work_id` projection. The latter includes four already-present book reviews as individual bibliographic records. Do not match reviews to the books they review, or equate distinct editions. `data/openalex-redirects.csv` preserves old and canonical IDs. The fixed Harvard Dataverse release is indexed independently as W7240247442, not as the evolving website. The OpenAlex identifier in the core entity graph is an index-record link, not a new historical assertion.

Before regenerating the bibliography, reconcile and review the register and its CSV projection; the generator refuses mismatched values. Run `python scripts/validate_openalex_integration.py .` after any change, alongside existing checks. The register and redirects are included in the core integrity manifest.

Consult each module's landing page, dictionary and manifest for current scope and release status. The main manifest covers the core exports; separate module manifests have different structures and coverage. A checksum verifies file integrity, not the historical accuracy of a statement. Evidence locators and confidence labels do not imply independent archival verification. Absence of a record is not evidence of historical absence.

## Published academic release

The fixed selective release **1.0**, published 27 November 2026, is available at [Harvard Dataverse, DOI 10.7910/DVN/LYPAQH](https://doi.org/10.7910/DVN/LYPAQH) ([Wikidata Q142312195](https://www.wikidata.org/wiki/Q142312195)). It contains 108 bibliographic records, 1,454 qualified relation statements and 143 publication-to-cluster links across seven clusters. It is distinct from the evolving website. Use the deposited package for reproducible analysis of that release; do not use its DOI as the identifier of later website-only modules.

## Citation and rights

Cite the specific publication, dataset or documentation page used; include the available version, URL and access date for evolving resources. For a fixed release use its DOI and version. `CITATION.cff` describes the website repository; it does not replace module-specific citations. See the [citation page](https://milos-timotijevic.github.io/citation/).

Original data processing, thematic classification and data structures are available under CC BY 4.0 to the extent of the author's licensing rights. Third-party material retains applicable rights and terms; full texts, photographs and third-party illustrations are not covered by that grant. The fixed Dataverse release separately declares MIT licensing for its original code. Consult each resource's documentation; this README does not declare a blanket licence for every repository file.

## Manual maintenance and validation

This is a static site. Prepare complete replacement files locally, preserve paths and stable identifiers, review changes, and upload manually to GitHub. No site generator, build system or new runtime dependency is required. Do not automatically merge experimental research results into the public graph. Keep fixed academic releases unchanged unless a separately approved release is prepared.

Existing read-only checks can be run from the repository root:

```text
python scripts/validate_site.py .
python scripts/validate_data.py --root .
python scripts/validate_embedded_jsonld.py .
python scripts/validate_knowledge_graph.py data/knowledge-graph.jsonld
python scripts/validate_homepage_contract.py .
python scripts/validate_llms_txt.py
python scripts/validate_sitemap.py sitemap.xml
python scripts/audit_accessibility.py .
python scripts/audit_maintainability.py .
```

When a manifest-covered file changes, update its byte count, checksum and logical record count where applicable. The existing validators are regression checks, not exhaustive historical, RDF or SHACL validation. Review specialised module integrity and cross-document semantics separately. No automated upload is required by this maintenance procedure.

### Research-module validation

The existing complete-site workflow also runs `python scripts/validate_research_data.py .` (standard library only). It checks entity, urban, 1901 and heritage manifest hashes, record counts, selected identifier references and controlled predicates, and the six heritage registers, including manifest completeness. This is a read-only check, not a generator or formal RDF/SHACL validation. Manual uploads remain the maintenance workflow.

Six byte-identical legacy copies of the 1901 module in `data/entities/` and the historical `data/knowledge-graph-corrected.jsonld` export are retained for potential external-link compatibility; use `data/1901/` and `data/knowledge-graph.jsonld` as the authoritative current resources. Do not edit the legacy copies independently. Removal is a separate decision after external dependency review.
