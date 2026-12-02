# Build tools

Scripts that generate the published files in `docs/` from the OWL/XML source in `src/ontology/`.

Requirements: Python 3.9+ and `rdflib` (`pip install rdflib`).

```sh
VERSION=2.0.0
SRC=src/ontology/data-curation-process-ontology-$VERSION.owl

# Serializations (Turtle, RDF/XML, JSON-LD) for the latest and the versioned path
mkdir -p docs/$VERSION
python3 tools/owx2rdf.py $SRC docs dcp-o
python3 tools/owx2rdf.py $SRC docs/$VERSION dcp-o
cp $SRC docs/dcp-o.owl
cp $SRC docs/$VERSION/dcp-o.owl

# HTML specification
python3 tools/build_spec.py docs/dcp-o.ttl docs/index.html figures
python3 tools/build_spec.py docs/dcp-o.ttl docs/$VERSION/index.html ../figures
```

`owx2rdf.py` converts only the OWL/XML constructs that dcp-o uses and stops with an error on anything else. If a future version adds new constructs (for example data properties), extend the converter or export the serializations from Protégé instead.

When a new version is released, keep the previous `docs/<version>/` folder unchanged and add a new one.
