# Data Curation Process Ontology (dcp-o)

The Data Curation Process Ontology (dcp-o) formalizes knowledge of data curation activities across research fields. It describes what each curation activity uses, what it produces, and which roles take part, so that curation workflows can be shared between people and information systems in a machine-readable form.

The ontology is built on the [W3C PROV Ontology (PROV-O)](https://www.w3.org/TR/prov-o/). Most activities follow the definitions of the [Data Curation Network](https://datacurationnetwork.org/), with some additions. It is maintained through collaboration between data curators in each field and ontologists working on knowledge sharing in information systems.

## Identifiers

| | IRI |
| --- | --- |
| Ontology | https://w3id.org/dcp-o |
| Current version | https://w3id.org/dcp-o/2.0.0 |
| Classes | `https://w3id.org/dcp-o#<ClassName>` (e.g. https://w3id.org/dcp-o#Appraisal) |
| Preferred prefix | `dcp:` |

The ontology IRI resolves by content negotiation: a browser receives the HTML specification, and RDF clients receive Turtle, RDF/XML, OWL/XML or JSON-LD according to their `Accept` header.

## Documentation

The specification is available at https://w3id.org/dcp-o (https://lodac.github.io/curation-ontology/).

## Contents

The ontology defines 102 classes in three hierarchies:

| Hierarchy | Parent | Classes |
| --- | --- | --- |
| Activities | `prov:Activity` | Data curation activities (Ingest, Appraisal, DataProcessing, DataEvaluation, DataPublishing) and data preservation activities |
| Entities | `prov:Entity` | Research objects, data curation resources and access rights information |
| Roles | `prov:Role` | Contributors to data curation, such as dataCurator, dataDepositer and repositorySystem |

dcp-o defines no properties of its own. Class restrictions use PROV-O properties such as `prov:used`, `prov:generated`, `prov:wasAssociatedWith` and `prov:hadRole`.

Activity classes are named in UpperCamelCase; Entity and Role classes in lowerCamelCase. Every class has an English and a Japanese `rdfs:label`, and an English `prov:definition`.

## Files

| File | Description |
| --- | --- |
| [src/ontology/data-curation-process-ontology-2.0.0.owl](src/ontology/data-curation-process-ontology-2.0.0.owl) | Current version (OWL/XML) |
| [src/ontology/data-curation-process-ontology-1.1.1.owl](src/ontology/data-curation-process-ontology-1.1.1.owl) | Previous version 1.1.1 |
| [src/ontology/data-curation-process-ontology-1.1.0.owl](src/ontology/data-curation-process-ontology-1.1.0.owl) | Previous version 1.1.0 |
| [src/ontology/data-curation-process-ontology-1.0.0.owl](src/ontology/data-curation-process-ontology-1.0.0.owl) | Previous version 1.0.0 |
| [examples/](examples/) | Data curation workflows of eight repositories and projects described with dcp-o |
| [docs/](docs/) | Published specification and serializations (Turtle, RDF/XML, OWL/XML, JSON-LD), served by GitHub Pages |
| [tools/](tools/) | Scripts that generate `docs/` from the OWL source |

## Usage

Open the OWL file in [Protégé](https://protege.stanford.edu/), or load it into any OWL tool that reads OWL/XML. The ontology imports PROV-O and FOAF, so loading it requires network access to those ontologies.

## Changes in 2.0.0

Version 2.0.0 is not backward compatible with 1.x because all IRIs have changed.

- The namespace moved from `http://www.semanticweb.org/2022/04/data-curation-process` to `https://w3id.org/dcp-o`. Local class names are unchanged, so data written for 1.1.1 can be migrated by replacing the namespace.
- English labels and definitions carry `@en`; the Japanese labels formerly given as `skos:altLabel` are now `rdfs:label@ja`.
- `RegisteringSoftware` now uses `prov:generated some softwareRegistry`, replacing the incorrect use of the PROV-O class `prov:Revision` as an object property.
- `Appraisal` now requires an agent in the role of `administrator` or `dataCurator`, instead of one agent holding both roles at once.
- Ontology metadata was added (`dcterms:title`, `dcterms:creator`, `dcterms:license`, `vann:preferredNamespacePrefix`, `owl:priorVersion` and others).

The full change history is recorded in the ontology's `skos:changeNote`.

## Citation

If you use dcp-o, please cite:

Minamiyama Y, Takeda H, Hayashi M, Asaoka M, Yamaji K (2024). A study on formalizing the knowledge of data curation activities across different fields. *PLoS ONE* 19(4): e0301772. https://doi.org/10.1371/journal.pone.0301772

Citation metadata for this repository is in [CITATION.cff](CITATION.cff).

## Publications

- Minamiyama Y, Takeda H, Hayashi M, Asaoka M, Yamaji K (2024). A study on formalizing the knowledge of data curation activities across different fields. *PLoS ONE* 19(4): e0301772. https://doi.org/10.1371/journal.pone.0301772
- Minamiyama Y, Takeda H, Hayashi M, Asaoka M, Yamaji K (2022). Development and utilization of data curation process ontology. Zenodo. https://doi.org/10.5281/zenodo.6624457

## License

[CC0 1.0 Universal](LICENSE)

## Contact

Yasuyuki Minamiyama, Institute of Social Science, The University of Tokyo, Japan (minamiyama@iss.u-tokyo.ac.jp). Please report issues and suggestions through [GitHub Issues](https://github.com/lodac/curation-ontology/issues).
