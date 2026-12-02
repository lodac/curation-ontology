"""Convert the dcp-o OWL/XML file to an rdflib Graph (constructs used by dcp-o only).

Usage: python3 -I owx2rdf.py <input.owl> <outdir> <basename>
Writes <basename>.ttl, <basename>.rdf (RDF/XML) and <basename>.jsonld.
Fails loudly on any construct it does not know.
"""
import sys
import xml.etree.ElementTree as ET
from rdflib import Graph, URIRef, Literal, BNode
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, OWL, XSD

O = '{http://www.w3.org/2002/07/owl#}'
XMLNS = '{http://www.w3.org/XML/1998/namespace}'


def tag(e):
    return e.tag.replace(O, '')


def convert(path):
    root = ET.parse(path).getroot()
    base = root.get(XMLNS + 'base') or root.get('ontologyIRI')
    prefixes = {p.get('name'): p.get('IRI') for p in root.findall(O + 'Prefix')}

    def iri(s):
        if s.startswith('#'):
            return URIRef(base + s)
        return URIRef(s)

    def ent(e):
        if e.get('IRI') is not None:
            return iri(e.get('IRI'))
        pfx, local = e.get('abbreviatedIRI').split(':', 1)
        return URIRef(prefixes[pfx] + local)

    g = Graph()
    for k, v in prefixes.items():
        g.bind(k if k else 'dcp', v)
    g.bind('dcterms', 'http://purl.org/dc/terms/')
    onto = URIRef(root.get('ontologyIRI'))
    g.add((onto, RDF.type, OWL.Ontology))
    if root.get('versionIRI'):
        g.add((onto, OWL.versionIRI, URIRef(root.get('versionIRI'))))

    def literal(e):
        lang = e.get(XMLNS + 'lang')
        dt = e.get('datatypeIRI')
        text = e.text or ''
        if lang:
            return Literal(text, lang=lang)
        if dt and dt not in ('http://www.w3.org/1999/02/22-rdf-syntax-ns#PlainLiteral',):
            return Literal(text, datatype=URIRef(dt))
        return Literal(text)

    def value(e):
        t = tag(e)
        if t == 'IRI':
            return iri(e.text.strip())
        if t == 'Literal':
            return literal(e)
        raise ValueError('annotation value ' + t)

    def cls(e):
        t = tag(e)
        if t == 'Class':
            return ent(e)
        node = BNode()
        if t in ('ObjectIntersectionOf', 'ObjectUnionOf'):
            g.add((node, RDF.type, OWL.Class))
            lst = BNode()
            Collection(g, lst, [cls(c) for c in e])
            g.add((node, OWL.intersectionOf if t == 'ObjectIntersectionOf' else OWL.unionOf, lst))
            return node
        g.add((node, RDF.type, OWL.Restriction))
        kids = list(e)
        if tag(kids[0]) != 'ObjectProperty':
            raise ValueError('restriction property ' + tag(kids[0]))
        g.add((node, OWL.onProperty, ent(kids[0])))
        if t in ('ObjectSomeValuesFrom', 'ObjectAllValuesFrom'):
            g.add((node, OWL.someValuesFrom if t == 'ObjectSomeValuesFrom' else OWL.allValuesFrom, cls(kids[1])))
            return node
        if t in ('ObjectMinCardinality', 'ObjectExactCardinality', 'ObjectMaxCardinality'):
            n = Literal(int(e.get('cardinality')), datatype=XSD.nonNegativeInteger)
            kind = {'ObjectMinCardinality': 'min', 'ObjectExactCardinality': '', 'ObjectMaxCardinality': 'max'}[t]
            if len(kids) > 1:
                prop = {'min': OWL.minQualifiedCardinality, '': OWL.qualifiedCardinality, 'max': OWL.maxQualifiedCardinality}[kind]
                g.add((node, prop, n))
                g.add((node, OWL.onClass, cls(kids[1])))
            else:
                prop = {'min': OWL.minCardinality, '': OWL.cardinality, 'max': OWL.maxCardinality}[kind]
                g.add((node, prop, n))
            return node
        raise ValueError('class expression ' + t)

    decl_type = {'Class': OWL.Class, 'ObjectProperty': OWL.ObjectProperty,
                 'AnnotationProperty': OWL.AnnotationProperty, 'DataProperty': OWL.DatatypeProperty}
    for ax in root:
        t = tag(ax)
        if t == 'Prefix':
            continue
        if t == 'Import':
            g.add((onto, OWL.imports, URIRef(ax.text.strip())))
        elif t == 'Annotation':
            p, v = list(ax)
            g.add((onto, ent(p), value(v)))
        elif t == 'Declaration':
            e = ax[0]
            g.add((ent(e), RDF.type, decl_type[tag(e)]))
        elif t == 'SubClassOf':
            a, b = list(ax)
            g.add((cls(a), RDFS.subClassOf, cls(b)))
        elif t == 'DisjointClasses':
            cs = [cls(c) for c in ax]
            if len(cs) == 2:
                g.add((cs[0], OWL.disjointWith, cs[1]))
            else:
                node = BNode(); lst = BNode()
                g.add((node, RDF.type, OWL.AllDisjointClasses))
                Collection(g, lst, cs)
                g.add((node, OWL.members, lst))
        elif t == 'SubObjectPropertyOf':
            a, b = list(ax)
            g.add((ent(a), RDFS.subPropertyOf, ent(b)))
        elif t == 'AnnotationAssertion':
            p, s, v = list(ax)
            g.add((iri(s.text.strip()), ent(p), value(v)))
        else:
            raise ValueError('axiom ' + t)
    return g


if __name__ == '__main__':
    src, outdir, name = sys.argv[1:4]
    g = convert(src)
    g.serialize(f'{outdir}/{name}.ttl', format='turtle')
    g.serialize(f'{outdir}/{name}.rdf', format='xml')
    g.serialize(f'{outdir}/{name}.jsonld', format='json-ld', indent=2)
    print('triples', len(g))
