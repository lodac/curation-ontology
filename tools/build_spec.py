"""Generate the dcp-o HTML specification from the Turtle serialization.

Usage: python3 -I build_spec.py <dcp-o.ttl> <out.html> <figures-dir-name-or-empty> [CITATION.cff]

The creator line and "Cite as" are taken from CITATION.cff (default: ./CITATION.cff).
"""
import sys, html, re
from urllib.parse import quote
from rdflib import Graph, URIRef, BNode, Literal
from rdflib.namespace import RDF, RDFS, OWL, SKOS, DCTERMS
from rdflib.collection import Collection
import yaml

PROV = 'http://www.w3.org/ns/prov#'
FOAF = 'http://xmlns.com/foaf/0.1/'
D = 'https://w3id.org/dcp-o#'
ONT = URIRef('https://w3id.org/dcp-o')
VANN = 'http://purl.org/vocab/vann/'

src, out = sys.argv[1], sys.argv[2]
g = Graph().parse(src)
esc = html.escape


def local(u):
    s = str(u)
    for ns, p in ((D, ''), (PROV, 'prov:'), (FOAF, 'foaf:')):
        if s.startswith(ns):
            return p + s[len(ns):]
    return s


def link(u):
    s = str(u)
    if s.startswith(D):
        n = s[len(D):]
        return f'<a href="#{n}" class="cls"><code>{n}</code></a>'
    if s.startswith(PROV):
        return f'<a href="https://www.w3.org/TR/prov-o/#{s[len(PROV):]}" class="ext"><code>prov:{s[len(PROV):]}</code></a>'
    if s.startswith(FOAF):
        return f'<a href="http://xmlns.com/foaf/spec/#term_{s[len(FOAF):]}" class="ext"><code>foaf:{s[len(FOAF):]}</code></a>'
    return f'<code>{esc(s)}</code>'


def text(lit_or_none):
    return esc(str(lit_or_none)) if lit_or_none is not None else ''


def en(s, p):
    for o in g.objects(s, p):
        if isinstance(o, Literal) and o.language in ('en', None):
            return o
    return None


classes = sorted({s for s in g.subjects(RDF.type, OWL.Class) if isinstance(s, URIRef) and str(s).startswith(D)},
                 key=lambda u: str(u))
named_super = {c: [o for o in g.objects(c, RDFS.subClassOf) if isinstance(o, URIRef)] for c in classes}
children = {}
for c, sups in named_super.items():
    for s in sups:
        children.setdefault(s, []).append(c)
LIFECYCLE = ['Ingest', 'Appraisal', 'DataProcessing', 'DataEvaluation', 'DataPublishing']
for k in children:
    children[k].sort(key=lambda u: (LIFECYCLE.index(str(u)[len(D):]) if str(u)[len(D):] in LIFECYCLE else 99, str(u)))


def root_of(c):
    seen = c
    while True:
        sups = named_super.get(seen, [])
        if not sups:
            return None
        s = sups[0]
        if str(s).startswith(PROV):
            return local(s)
        seen = s


kind = {c: root_of(c) for c in classes}


def expr(o):
    """Render a class expression (named class, union, intersection)."""
    if isinstance(o, URIRef):
        return link(o)
    for p, word in ((OWL.unionOf, ' or '), (OWL.intersectionOf, ' and ')):
        lst = g.value(o, p)
        if lst is not None:
            return '(' + word.join(expr(x) for x in Collection(g, lst)) + ')'
    return '?'


def restrictions(c):
    rows = []
    for o in g.objects(c, RDFS.subClassOf):
        if not isinstance(o, BNode) or (o, RDF.type, OWL.Restriction) not in g:
            continue
        prop = g.value(o, OWL.onProperty)
        filler = g.value(o, OWL.someValuesFrom) or g.value(o, OWL.allValuesFrom) or g.value(o, OWL.onClass)
        if g.value(o, OWL.someValuesFrom) is not None:
            q, qs = 'some', 'at least one'
        elif g.value(o, OWL.allValuesFrom) is not None:
            q, qs = 'only', 'only'
        elif g.value(o, OWL.minQualifiedCardinality) is not None:
            n = int(g.value(o, OWL.minQualifiedCardinality)); q, qs = f'min {n}', f'at least {n}'
        elif g.value(o, OWL.qualifiedCardinality) is not None:
            n = int(g.value(o, OWL.qualifiedCardinality)); q, qs = f'exactly {n}', f'exactly {n}'
        else:
            q, qs = '?', '?'
        rows.append((str(prop), q, filler))
    rows.sort(key=lambda r: (r[0], r[1], expr(r[2])))
    return rows


def named_in(o):
    if isinstance(o, URIRef):
        return [o]
    res = []
    for p in (OWL.unionOf, OWL.intersectionOf):
        lst = g.value(o, p)
        if lst is not None:
            for x in Collection(g, lst):
                res += named_in(x)
    return res


R = {c: restrictions(c) for c in classes}
reverse = {}
for c in classes:
    for prop, q, filler in R[c]:
        for f in named_in(filler):
            reverse.setdefault((f, prop), set()).add(c)

PROP_LABEL = [
    (PROV + 'used', 'Uses (input)'),
    (PROV + 'generated', 'Generates (output)'),
    (PROV + 'wasAssociatedWith', 'Associated agent'),
    (PROV + 'hadRole', 'Role'),
    (PROV + 'influenced', 'Influences'),
    (PROV + 'wasInformedBy', 'Informed by'),
    (PROV + 'wasDerivedFrom', 'Derived from'),
    (FOAF + 'primaryTopic', 'Primary topic'),
]


def entry(c):
    n = str(c)[len(D):]
    lab_ja = next((o for o in g.objects(c, RDFS.label) if getattr(o, 'language', None) == 'ja'), None)
    defin = en(c, URIRef(PROV + 'definition'))
    h = [f'<section class="entry" id="{n}">',
         f'<h4><span class="kind">{esc(kind[c].split(":")[1])}</span> {n}</h4>',
         f'<p class="iri"><code>{D}{n}</code></p>']
    if defin is not None:
        h.append(f'<p class="def">{text(defin)}</p>')
    h.append('<dl>')
    h.append(f'<dt>Subclass of</dt><dd>{", ".join(link(s) for s in named_super[c])}</dd>')
    if children.get(c):
        h.append(f'<dt>Subclasses</dt><dd>{", ".join(link(s) for s in children[c])}</dd>')
    for prop, label in PROP_LABEL:
        rs = [(q, f) for p, q, f in R[c] if p == prop]
        if rs:
            items = ''.join(f'<li><span class="q">{esc(q)}</span> {expr(f)}</li>' for q, f in rs)
            h.append(f'<dt>{label} <span class="via">{link(URIRef(prop))}</span></dt><dd><ul class="rl">{items}</ul></dd>')
    # reverse links for entities and roles
    for prop, label in ((PROV + 'used', 'Used by'), (PROV + 'generated', 'Generated by'),
                        (PROV + 'hadRole', 'Played in'), (PROV + 'wasDerivedFrom', 'Source of'),
                        (FOAF + 'primaryTopic', 'Primary topic of'), (PROV + 'influenced', 'Influenced by'),
                        (PROV + 'wasInformedBy', 'Informs')):
        users = reverse.get((c, prop))
        if users:
            h.append(f'<dt>{label}</dt><dd>{", ".join(link(u) for u in sorted(users, key=str))}</dd>')
    h.append('</dl></section>')
    return '\n'.join(h)


def tree(c, depth=0):
    kids = children.get(c, [])
    inner = f'<ul>{"".join(tree(k, depth + 1) for k in kids)}</ul>' if kids else ''
    return f'<li>{link(c) if str(c).startswith(D) else link(c)}{inner}</li>'


def ordered_subtree(c):
    res = [c]
    for k in children.get(c, []):
        res += ordered_subtree(k)
    return res


P = lambda x: URIRef(PROV + x)
ACT_ROOT = URIRef(D + 'DataLifecycleActivities')
CUR = URIRef(D + 'DataCurationActivities')
PRES = URIRef(D + 'DataPreservationActivities')
STAGES = ['Ingest', 'Appraisal', 'DataProcessing', 'DataEvaluation', 'DataPublishing']
ENT_GROUPS = ['researchObject', 'dataCurationResources', 'accessRightsInformation']
ROLE_ROOT = URIRef(D + 'dataCurationContributor')

counts = {k: sum(1 for c in classes if kind[c] == k) for k in ('prov:Activity', 'prov:Entity', 'prov:Role')}

meta = {
    'title': en(ONT, DCTERMS.title),
    'comment': en(ONT, RDFS.comment),
    'version': g.value(ONT, OWL.versionInfo),
    'versionIRI': g.value(ONT, OWL.versionIRI),
    'prior': g.value(ONT, OWL.priorVersion),
    'modified': g.value(ONT, DCTERMS.modified),
    'cite': g.value(ONT, DCTERMS.bibliographicCitation),
    'changes': en(ONT, SKOS.changeNote),
}


CFF_PATH = sys.argv[4] if len(sys.argv) > 4 else 'CITATION.cff'
cff = yaml.safe_load(open(CFF_PATH, encoding='utf-8'))
CFF_URL = 'https://github.com/lodac/curation-ontology/blob/main/CITATION.cff'


def cff_creators():
    out = []
    for a in cff.get('authors', []):
        name = ' '.join(x for x in (a.get('given-names'), a.get('family-names')) if x) or a.get('name', '')
        part = esc(name)
        if a.get('orcid'):
            part += f' (<a href="{esc(a["orcid"])}">ORCID</a>)'
        aff = ', '.join(x for x in (a.get('affiliation'), a.get('country') or 'Japan') if x)
        out.append(part + ', ' + esc(aff))
    return '; '.join(out)


def cff_citation():
    names = []
    for a in cff.get('authors', []):
        if a.get('family-names'):
            initials = ' '.join(w[0] + '.' for w in a.get('given-names', '').split())
            names.append(f"{a['family-names']}, {initials}".strip(', '))
        else:
            names.append(a.get('name', ''))
    who = names[0] if len(names) == 1 else ', '.join(names[:-1]) + ', & ' + names[-1]
    year = f" ({str(cff['date-released'])[:4]})" if cff.get('date-released') else ''
    kind = {'dataset': 'Data set', 'software': 'Computer software'}.get(cff.get('type', 'software'), '')
    title = f"<em>{esc(cff['title'])}</em>"
    if cff.get('version'):
        title += f" (Version {esc(str(cff['version']))})"
    if kind:
        title += f' [{kind}]'
    link = cff.get('doi') and f"https://doi.org/{cff['doi']}" or cff.get('url') or cff.get('repository-code')
    tail = f' <a href="{esc(link)}">{esc(link)}</a>' if link else ''
    lead = f'{esc(who)}{year}'
    lead += '' if lead.endswith('.') else '.'
    return f'{lead} {title}.{tail} (from <a href="{CFF_URL}">CITATION.cff</a>)'


def changelog_html(note):
    out, cur = [], None
    for line in str(note).splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r'Changes in v\.?(.+)', line)
        if m:
            if cur:
                out.append('</ul>')
            out.append(f'<h3>Version {esc(m.group(1))}</h3><ul>')
            cur = True
        else:
            out.append(f'<li>{esc(line.lstrip("- "))}</li>')
    if cur:
        out.append('</ul>')
    return '\n'.join(out)


def xref_rows():
    rows = []
    for c in ordered_subtree(ACT_ROOT):
        def cell(prop):
            fs = [f for p, q, f in R[c] if p == PROV + prop]
            return '<br>'.join(expr(f) for f in fs) or '<span class="none">–</span>'
        rows.append(f'<tr><td>{link(c)}</td><td>{cell("used")}</td><td>{cell("generated")}</td>'
                    f'<td>{cell("hadRole")}</td><td>{cell("wasAssociatedWith")}</td></tr>')
    return '\n'.join(rows)


figs = sys.argv[3] if len(sys.argv) > 3 else ''
FIGURES = ['DARWIN', 'DiPLAS', 'GED', 'IUGONET', 'khirin', 'MDR', 'NBDC archive', 'RUDA']

css = open(sys.argv[0].replace('build_spec.py', 'spec.css')).read()
core_svg = open(sys.argv[0].replace('build_spec.py', 'core.svg')).read()

toc = [
    ('abstract', 'Abstract'), ('status', 'Status of This Document'),
    ('introduction', '1. Introduction'), ('overview', '2. Overview'),
    ('activities', '3. Data Curation Activities'), ('entities', '4. Entities'),
    ('roles', '5. Agents and Roles'), ('properties', '6. Properties'),
    ('xref', '7. Cross-reference'), ('examples', '8. Examples'),
    ('usage', '9. Using dcp-o'), ('changes', '10. Change Log'),
    ('downloads', 'A. Serializations and Downloads'), ('references', 'B. References'),
]

H = []
w = H.append
w(f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{text(meta["title"])} (dcp-o) {text(meta["version"])}</title>
<link rel="alternate" type="text/turtle" href="dcp-o.ttl">
<link rel="alternate" type="application/rdf+xml" href="dcp-o.rdf">
<link rel="alternate" type="application/owl+xml" href="dcp-o.owl">
<link rel="alternate" type="application/ld+json" href="dcp-o.jsonld">
<style>{css}</style>
</head>
<body>
<nav id="toc"><p class="toc-title">Contents</p><ol>
{"".join(f'<li><a href="#{i}">{esc(t)}</a></li>' for i, t in toc)}
</ol></nav>
<main>
<header>
<p class="kicker">Ontology specification</p>
<h1>{text(meta["title"])} <span class="abbr">(dcp-o)</span></h1>
<p class="subtitle">Version {text(meta["version"])} · {text(meta["modified"])}</p>
<dl class="meta">
<dt>This version</dt><dd><a href="{meta["versionIRI"]}">{meta["versionIRI"]}</a></dd>
<dt>Latest version</dt><dd><a href="https://w3id.org/dcp-o">https://w3id.org/dcp-o</a></dd>
<dt>Previous version</dt><dd><code>{meta["prior"]}</code> (<a href="https://github.com/lodac/curation-ontology/blob/main/src/ontology/data-curation-process-ontology-1.1.1.owl">OWL file</a>)</dd>
<dt>Namespace</dt><dd><code>https://w3id.org/dcp-o#</code> · preferred prefix <code>dcp:</code></dd>
<dt>Creator</dt><dd>{cff_creators()}</dd>
<dt>Imports</dt><dd><a href="https://www.w3.org/TR/prov-o/">PROV-O</a> (2013-04-30), <a href="http://xmlns.com/foaf/spec/">FOAF</a></dd>
<dt>Download</dt><dd><a href="dcp-o.ttl">Turtle</a> · <a href="dcp-o.rdf">RDF/XML</a> · <a href="dcp-o.owl">OWL/XML</a> · <a href="dcp-o.jsonld">JSON-LD</a></dd>
<dt>Source</dt><dd><a href="https://github.com/lodac/curation-ontology">github.com/lodac/curation-ontology</a> · <a href="https://github.com/lodac/curation-ontology/issues">Issues</a></dd>
<dt>License</dt><dd><a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0 Universal</a></dd>
<dt>Cite as</dt><dd>{cff_citation()}</dd>
</dl>
</header>

<section id="abstract"><h2>Abstract</h2>
<p>{text(meta["comment"])}</p>
</section>

<section id="status"><h2>Status of This Document</h2>
<p>This document specifies version {text(meta["version"])} of dcp-o. It is generated from the ontology file, so the class entries, cross-reference table and change log always match the published OWL file.</p>
<p>Version 2.0.0 moved the ontology to the permanent namespace <code>https://w3id.org/dcp-o</code>. Class local names are unchanged from version 1.1.1, so data written for 1.x can be migrated by replacing the namespace. Comments and suggestions are welcome as <a href="https://github.com/lodac/curation-ontology/issues">GitHub issues</a>.</p>
</section>

<section id="introduction"><h2>1. Introduction</h2>
<h3 id="motivation">1.1 Background and motivation</h3>
<p>Semantic interoperability in the research process is essential for interpreting and accessing research data. dcp-o represents the structure of data curation activities in a machine-readable form, so that knowledge about curation can be shared between people and information systems in a scalable way.</p>
<p>The ontology is meant to be maintained through collaboration between data curators in each field and ontologists who work on knowledge sharing in information systems.</p>
<h3 id="scope">1.2 Scope</h3>
<p>dcp-o covers the theoretical lifecycle of data curation across research fields: the activities curators carry out, the resources and records those activities use and produce, and the roles of the people and systems involved. It can describe both potential (planned) and completed curation activities. It does not describe the content of research data itself.</p>
<h3 id="conventions">1.3 Conventions and namespaces</h3>
<table class="plain"><thead><tr><th>Prefix</th><th>Namespace</th></tr></thead><tbody>
<tr><td><code>dcp:</code></td><td><code>https://w3id.org/dcp-o#</code></td></tr>
<tr><td><code>prov:</code></td><td><code>http://www.w3.org/ns/prov#</code></td></tr>
<tr><td><code>foaf:</code></td><td><code>http://xmlns.com/foaf/0.1/</code></td></tr>
<tr><td><code>rdfs:</code></td><td><code>http://www.w3.org/2000/01/rdf-schema#</code></td></tr>
<tr><td><code>owl:</code></td><td><code>http://www.w3.org/2002/07/owl#</code></td></tr>
</tbody></table>
<p>Activity classes are named in UpperCamelCase (e.g. <code>dcp:Appraisal</code>); Entity and Role classes are named in lowerCamelCase (e.g. <code>dcp:researchData</code>, <code>dcp:dataCurator</code>). Every class has an English label, an English definition (<code>prov:definition</code>) and a Japanese label.</p>
<p>In class entries, a restriction is shown as a quantifier followed by a class: <em>some</em> (at least one), <em>only</em> (all values must be of this class), <em>min n</em> and <em>exactly n</em> (qualified cardinalities).</p>
</section>

<section id="overview"><h2>2. Overview</h2>
<h3 id="design">2.1 Design principles</h3>
<p>dcp-o is built on the <a href="https://www.w3.org/TR/prov-o/">W3C PROV Ontology</a>. Every dcp-o class specializes <code>prov:Activity</code>, <code>prov:Entity</code> or <code>prov:Role</code>, and dcp-o defines no properties of its own: what an activity needs and produces is expressed as OWL restrictions on PROV-O properties. Most activities follow the definitions of the <a href="https://datacurationnetwork.org/">Data Curation Network</a>, with some additions.</p>
<p>Agents are not subclassed. A curation agent is a <code>prov:Person</code>, <code>prov:Organization</code> or <code>prov:SoftwareAgent</code>, and its part in an activity is given by a role under <code>dcp:dataCurationContributor</code>, connected through <code>prov:hadRole</code>.</p>
<h3 id="core-model">2.2 Core model</h3>
<figure class="diagram">{core_svg}
<figcaption>An activity uses and generates entities, is associated with agents, and names the roles they play.</figcaption></figure>
<h3 id="hierarchies">2.3 Class hierarchies at a glance</h3>
<p>dcp-o defines {len(classes)} classes: {counts["prov:Activity"]} activities, {counts["prov:Entity"]} entities and {counts["prov:Role"]} roles.</p>
<div class="trees">
<div><h4>prov:Activity</h4><ul class="tree">{tree(ACT_ROOT)}</ul></div>
<div><h4>prov:Entity</h4><ul class="tree">{"".join(tree(URIRef(D + e)) for e in ENT_GROUPS)}</ul></div>
<div><h4>prov:Role</h4><ul class="tree">{tree(ROLE_ROOT)}</ul></div>
</div>
</section>
''')

w('<section id="activities"><h2>3. Data Curation Activities</h2>')
w(f'<p>Activities are organized as a lifecycle under {link(ACT_ROOT)}: curation activities from ingest to publishing, and preservation activities that keep data usable afterwards. {link(CUR)} and {link(PRES)} are disjoint.</p>')
w(f'<h3 id="sec-lifecycle">3.1 Top-level activities</h3>')
for c in (ACT_ROOT, CUR, PRES):
    w(entry(c))
w('<h3 id="sec-curation">3.2 Data curation activities</h3>')
for i, st in enumerate(STAGES, 1):
    s = URIRef(D + st)
    w(f'<h4 class="stage" id="stage-{st}">3.2.{i} {st}</h4>')
    for c in ordered_subtree(s):
        w(entry(c))
w('<h3 id="sec-preservation">3.3 Data preservation activities</h3>')
for c in ordered_subtree(PRES)[1:]:
    w(entry(c))
w('</section>')

w('<section id="entities"><h2>4. Entities</h2>')
w('<p>Entities fall into three groups: research objects (the data and the records around it), data curation resources (policies, schemas and registries that guide curation), and access rights information.</p>')
for i, e in enumerate(ENT_GROUPS, 1):
    w(f'<h3 id="sec-{e}">4.{i} {e}</h3>')
    for c in ordered_subtree(URIRef(D + e)):
        w(entry(c))
w('</section>')

w('<section id="roles"><h2>5. Agents and Roles</h2>')
w(f'<p>Roles specialize {link(ROLE_ROOT)}. An activity is associated with an agent through <code>prov:wasAssociatedWith</code> and names the agent&#8217;s role through <code>prov:hadRole</code>, declared in dcp-o as a sub-property of <code>prov:qualifiedAssociation</code>.</p>')
for c in ordered_subtree(ROLE_ROOT):
    w(entry(c))
w('</section>')

prop_counts = {}
for c in classes:
    for p, q, f in R[c]:
        prop_counts[p] = prop_counts.get(p, 0) + 1
w('<section id="properties"><h2>6. Properties</h2>')
w('<p>dcp-o reuses properties from PROV-O and FOAF. The table lists each property and how many class restrictions in dcp-o use it.</p>')
w('<table class="plain"><thead><tr><th>Property</th><th>Use in dcp-o</th><th>Restrictions</th></tr></thead><tbody>')
uses = {
    PROV + 'used': 'Inputs of an activity', PROV + 'generated': 'Outputs of an activity',
    PROV + 'wasAssociatedWith': 'Agents taking part in an activity', PROV + 'hadRole': 'Roles of those agents',
    PROV + 'influenced': 'Activities that an activity affects', PROV + 'wasInformedBy': 'Activities whose results an activity depends on',
    PROV + 'wasDerivedFrom': 'Entities derived from other entities', FOAF + 'primaryTopic': 'The subject an entity is about',
}
for p, use in uses.items():
    w(f'<tr><td>{link(URIRef(p))}</td><td>{use}</td><td class="num">{prop_counts.get(p, 0)}</td></tr>')
w('</tbody></table>')
w('<p>dcp-o declares <code>prov:hadRole</code> as a sub-property of <code>prov:qualifiedAssociation</code>, so that roles can be stated directly on activities.</p></section>')

w('<section id="xref"><h2>7. Cross-reference: activities, inputs, outputs and roles</h2>')
w('<p>One row per activity, in lifecycle order. Only restrictions stated on the class itself are shown; inherited restrictions appear on the parent rows.</p>')
w('<div class="scroll"><table class="xref"><thead><tr><th>Activity</th><th>Uses</th><th>Generates</th><th>Role</th><th>Agent</th></tr></thead><tbody>')
w(xref_rows())
w('</tbody></table></div></section>')

w('<section id="examples"><h2>8. Examples</h2>')
w('<h3 id="ex-rdf">8.1 Describing a curation activity</h3>')
w('''<p>A minimal description of minting a DOI for a curated dataset through an external registration service, following the restrictions on <a href="#MintingPersistentIdentifier"><code>MintingPersistentIdentifier</code></a>:</p>
<pre><code>@prefix dcp:  &lt;https://w3id.org/dcp-o#&gt; .
@prefix prov: &lt;http://www.w3.org/ns/prov#&gt; .
@prefix ex:   &lt;https://example.org/&gt; .

ex:minting-001 a dcp:MintingPersistentIdentifier ;
    prov:used ex:dataset-42 , ex:dataset-42-index ;
    prov:generated ex:doi-42 ;
    prov:wasAssociatedWith ex:doi-registration-service ;
    prov:hadRole ex:registration-role .

ex:dataset-42 a dcp:curatedData .
ex:dataset-42-index a dcp:indexingInformation .
ex:doi-42 a dcp:persistentIdentifier .
ex:doi-registration-service a prov:SoftwareAgent .
ex:registration-role a dcp:externalServiceProvider .</code></pre>''')
if figs:
    w('<h3 id="ex-cases">8.2 Curation workflows in practice</h3>')
    w('<p>The following figures describe the data curation workflows of eight repositories and projects with dcp-o.</p><div class="figs">')
    for f in FIGURES:
        w(f'<figure><a href="{figs}/{quote(f)}.png"><img src="{figs}/{quote(f)}.png" alt="Data curation workflow of {esc(f)} described with dcp-o" loading="lazy"></a><figcaption>{esc(f)}</figcaption></figure>')
    w('</div>')
w('</section>')

w('''<section id="usage"><h2>9. Using dcp-o</h2>
<p>Open the ontology in <a href="https://protege.stanford.edu/">Protégé</a> or load it into any RDF or OWL tool. The ontology imports PROV-O and FOAF.</p>
<p>The ontology IRI supports content negotiation:</p>
<pre><code>curl -L -H "Accept: text/turtle" https://w3id.org/dcp-o</code></pre>
<p>Example query: which activities generate persistent identifiers?</p>
<pre><code>PREFIX dcp:  &lt;https://w3id.org/dcp-o#&gt;
PREFIX prov: &lt;http://www.w3.org/ns/prov#&gt;
PREFIX owl:  &lt;http://www.w3.org/2002/07/owl#&gt;
PREFIX rdfs: &lt;http://www.w3.org/2000/01/rdf-schema#&gt;

SELECT ?activity WHERE {
  ?activity rdfs:subClassOf [ owl:onProperty prov:generated ;
                              owl:someValuesFrom|owl:onClass dcp:persistentIdentifier ] .
}</code></pre>
</section>''')

w(f'<section id="changes"><h2>10. Change Log</h2>{changelog_html(meta["changes"])}</section>')

w('''<section id="downloads"><h2>A. Serializations and Downloads</h2>
<table class="plain"><thead><tr><th>Format</th><th>Media type</th><th>File</th></tr></thead><tbody>
<tr><td>Turtle</td><td><code>text/turtle</code></td><td><a href="dcp-o.ttl">dcp-o.ttl</a></td></tr>
<tr><td>RDF/XML</td><td><code>application/rdf+xml</code></td><td><a href="dcp-o.rdf">dcp-o.rdf</a></td></tr>
<tr><td>OWL/XML</td><td><code>application/owl+xml</code></td><td><a href="dcp-o.owl">dcp-o.owl</a></td></tr>
<tr><td>JSON-LD</td><td><code>application/ld+json</code></td><td><a href="dcp-o.jsonld">dcp-o.jsonld</a></td></tr>
</tbody></table>
<p>Version 1.x files are kept in the <a href="https://github.com/lodac/curation-ontology/tree/main/src/ontology">source repository</a>.</p>
</section>''')

w('''<section id="references"><h2>B. References</h2>
<ul class="refs">
<li>Minamiyama Y, Takeda H, Hayashi M, Asaoka M, Yamaji K (2024). A study on formalizing the knowledge of data curation activities across different fields. <em>PLoS ONE</em> 19(4): e0301772. <a href="https://doi.org/10.1371/journal.pone.0301772">doi:10.1371/journal.pone.0301772</a></li>
<li>Minamiyama Y, Takeda H, Hayashi M, Asaoka M, Yamaji K (2022). Development and utilization of data curation process ontology. Zenodo. <a href="https://doi.org/10.5281/zenodo.6624457">doi:10.5281/zenodo.6624457</a></li>
<li>Lebo T, Sahoo S, McGuinness D (eds.) (2013). PROV-O: The PROV Ontology. W3C Recommendation. <a href="https://www.w3.org/TR/prov-o/">https://www.w3.org/TR/prov-o/</a></li>
<li>Data Curation Network. <a href="https://datacurationnetwork.org/">https://datacurationnetwork.org/</a></li>
</ul>
</section>
</main>
</body>
</html>''')

open(out, 'w', encoding='utf-8').write('\n'.join(H) + '\n')
print('classes', len(classes), counts)
