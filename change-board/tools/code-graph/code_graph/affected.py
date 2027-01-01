"""What changed -> which tests to run (blast radius), with the path that picked each one and every place it was widened.

  bin/affected-tests --path DIR (--base REF [--head REF] | --file P ...) [--level file|method] [--scope graph|service] [--specs changed|same|off]
                     [--contract CLASS ...] [--md]

JSON on stdout by default (--md for people). Its shape is `affected-tests/1`: openspec spec `affected-tests`, Key Entities.

It reads Graphify's own graph.json, not the merged pickle: `implements`, `dispatches_to` and the names of outside types
(annotations such as @SpringBootTest) are only there. The walk is over files: one file depends on another when anything in
it calls, names, imports or derives from anything in the other. Graphify misses class literals and constants of the same
package (`Kind.ALL`, `App.class`), so a Java file also depends on every class it can see and whose name it writes. An interface also depends on what implements it, so a
change behind an injected interface reaches the code that was given only the interface.

What the graph cannot see is widened, never guessed away:
  - a test that goes in through the application's own door (an HTTP client, a started application, a scan of its classes) runs
    when anything that application is made of changes: what the framework wires behind that door is not in the graph.
    A test that only shares the started context and builds its own objects is left to the graph
  - build files, resources (migrations, settings), shared test tools, files the graph does not know -> the whole module
    and the modules that depend on it
  - a changed source file no test reaches, in a module no test enters -> the whole module
  - contract tests (between services) are always added
  - tests that write the number of a requirement whose text changed (affected_links.py): only ever added, never a reason to leave a test out
Only the Maven layout is known (`pom.xml` modules, `src/main`, `src/test`, surefire's class names).
"""
import argparse, collections, functools, json, os, posixpath, re, shutil, subprocess, sys, tarfile, time
import xml.etree.ElementTree as ET
from pathlib import Path

from .mask import mask

DEPENDS = {'calls', 'indirect_call', 'references', 'imports', 'imports_from', 'dynamic_import', 're_exports', 'inherits', 'extends',
           'implements', 'uses', 'mixes_in', 'embeds', 'requires', 'dispatches_to'}
DERIVES = {'inherits', 'extends', 'implements'}
CALLS = {'calls', 'indirect_call', 'references', 'uses', 'inherits', 'extends', 'implements', 'dispatches_to'}
PARTS = {'method', 'contains'}
APP_CLASS = {'springbootapplication', 'enableautoconfiguration', 'springbootconfiguration', 'quarkusmain'}
APP_START = {'springapplication', 'springapplicationbuilder'}         # a class with a main() that starts one, whatever it is marked with
# outside types, by their simple names in lower case (Graphify spells some of them so)
CONTEXT = {'springboottest', 'contextconfiguration', 'springjunitconfig', 'springjunitwebconfig', 'webmvctest', 'datajpatest', 'jdbctest',
           'applicationmoduletest', 'quarkustest'}
DOOR = {'mockmvc', 'mockmvctester', 'mvctestresult', 'resultactions', 'testresttemplate', 'resttestclient', 'webtestclient', 'restclient', 'resttemplate',
        'webclient', 'httpclient', 'httpurlconnection', 'springapplication', 'springapplicationbuilder', 'applicationmodules', 'classfileimporter',
        'requestmappinghandlermapping', 'applicationcontextrunner'}
# libraries that call an address, by what a file imports: their own names (`given`, `Request`) say too little
CLIENTS = ('io.restassured.', 'okhttp3.', 'retrofit2.', 'org.apache.http.', 'org.apache.hc.client5.', 'org.apache.commons.httpclient.', 'feign.',
           'org.springframework.cloud.openfeign.', 'kong.unirest.', 'com.mashape.unirest.', 'org.asynchttpclient.', 'reactor.netty.http.client.',
           'java.net.http.', 'jakarta.ws.rs.client.', 'javax.ws.rs.client.', 'org.htmlunit.', 'com.gargoylesoftware.htmlunit.', 'org.springframework.ws.client.',
           'org.springframework.graphql.test.', 'org.springframework.web.socket.client.', 'org.springframework.web.reactive.function.client.')
TESTS = {'test', 'parameterizedtest', 'repeatedtest', 'testfactory', 'testtemplate', 'archtest', 'property'}
LIFECYCLE = {'beforeeach', 'aftereach', 'beforeall', 'afterall', 'dynamicpropertysource', 'bean'}
DOCS = ('.md', '.adoc', '.txt', '.png', '.jpg', '.svg', '.tsv', '.csv')
FORMAT = 'affected-tests/1'
# why a test is in the list, nearest reason first
REASONS = ('changed_test', 'depends', 'reads_file', 'spec', 'service', 'door', 'context', 'widened', 'contract')

# Graphify makes no link for a call with one of these names (Python's own functions, dropped for every language): `list()` is a common helper in Java
DROPPED = {'all', 'any', 'dir', 'filter', 'hash', 'id', 'iter', 'list', 'map', 'max', 'min', 'next', 'open', 'print', 'range', 'reversed', 'round', 'set',
           'sorted', 'sum', 'type'}
_CALL = re.compile(r'(\.\s*)?\b([a-z]\w*)\s*\(')

_NOT_CODE = re.compile(r'"""(?:\\.|[^\\])*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'|//[^\n]*|/\*.*?\*/', re.S)
_WORD = re.compile(r'\b[A-Z]\w*')
_IMPORT = re.compile(r'^import\s+(?:static\s+)?([\w.]+(?:\.\*)?)\s*;', re.M)

def _last(label):
    return label.lstrip('.').removesuffix('()').rsplit('.', 1)[-1].lower()

def is_java_test(path):
    """surefire's default: Test*.java, *Test.java, *Tests.java, *TestCase.java under src/test."""
    base = path.rsplit('/', 1)[-1]
    return '/src/test/java/' in '/' + path and base.endswith('.java') and (base.startswith('Test') or base[:-5].endswith(('Test', 'Tests', 'TestCase')))

def class_name(path):
    return ('/' + path).split('/src/test/java/', 1)[-1].removesuffix('.java').replace('/', '.')

_SCOPES = ('test', 'system', 'provided', 'runtime', 'compile')        # the later, the wider

def _pom(root, d):
    """one pom, with what it takes from its parents (folders are written with / on every system, as git and the graph write their paths): {'id', 'deps': {artifactId: widest scope}, 'above': its parent and the BOMs it imports, 'lists'}"""
    ns = '{http://maven.apache.org/POM/4.0.0}'
    f = os.path.join(root, d, 'pom.xml')
    if not os.path.isfile(f):
        return None
    r = ET.parse(f).getroot()
    every = lambda *way: [(x.findtext(ns + 'artifactId'), x.findtext(ns + 'scope') or 'compile') for x in r.findall('/'.join(ns + w for w in way))]
    deps, parent = {}, r.findtext(f'{ns}parent/{ns}artifactId')
    def take(more):
        for a, s in more:                                    # the same module twice (its classes and its test-jar): the wider one counts
            deps[a] = max(deps.get(a, 'test'), s if s in _SCOPES else 'compile', key=_SCOPES.index)
    take(every('dependencies', 'dependency') + every('profiles', 'profile', 'dependencies', 'dependency'))
    if parent:
        up = r.findtext(f'{ns}parent/{ns}relativePath')
        up = posixpath.normpath(posixpath.join(d, ('../pom.xml' if up is None else up.strip()) or '.')).removesuffix('pom.xml').rstrip('/')
        up = '' if up == '.' else up
        above = _pom(root, up) if up != d and not up.startswith('..') else None
        if above and above['id'] == parent:                  # otherwise the parent is not of this repository
            take(above['deps'].items())
    return {'id': r.findtext(ns + 'artifactId'), 'deps': deps, 'lists': [posixpath.normpath(posixpath.join(d, m.text.strip())) for m in r.iter(ns + 'module')],
            'above': {parent} | {a for a, s in every('dependencyManagement', 'dependencies', 'dependency') if s == 'import'}}

def modules(root):
    """{module dir: {'id', 'deps': {module dir: scope}, 'under': the modules whose pom shapes this one's build: its parent, a BOM it imports,
    a pom that lists it}} from the poms the root pom lists (nested lists followed). The root itself is '.'."""
    found, todo = {}, ['']
    while todo:
        d = todo.pop()
        pom = _pom(root, d)
        if pom:
            found[d or '.'] = pom
            todo += pom['lists']
    ids = {m['id']: d for d, m in found.items()}
    return {d: {'id': m['id'], 'deps': {ids[a]: s for a, s in m['deps'].items() if a in ids and ids[a] != d},
                'under': {ids[a] for a in m['above'] if a in ids} | {k for k, o in found.items() if d in o['lists']}} for d, m in found.items()}

class Impact:
    def __init__(self, graph_json, root, contract=()):
        with open(graph_json, encoding='utf-8') as f:
            g = json.load(f)
        self.root, self.contract_extra = root, set(contract)
        self.nodes = {n['id']: n for n in g['nodes']}
        # Only relations known here, between code. A graph may also carry why something is so (rationale, decisions, attempts): those are
        # never walked, nor is any kind of node or link added later, until it is named above.
        known = {i for i, n in self.nodes.items() if not n.get('source_file') or self._is_code(n)}
        self.links = [l for l in g['links'] if l['relation'] in DEPENDS | PARTS and l['source'] in known and l['target'] in known]
        self.modules = modules(root)
        self.files = {n['source_file'] for n in g['nodes'] if n.get('source_file') and self._is_code(n)}
        self._file_edges()
        # named like a test but with no mark we know: a helper when others use it (TestClock), otherwise counted, so that it cannot be left out silently
        # and only what the root's build runs: a folder with a build of its own is another repository to it
        self.tests = {f for f in self.files if is_java_test(f) and self.module_of(f) and (self._has_tests(f) or not self.users[f])}
        self._apps()

    @staticmethod
    def _is_code(n):
        return n.get('_origin') == 'ast' and n.get('file_type') == 'code'

    def _has_tests(self, path):
        """some class in it has a test method of its own or an inherited one (helpers named Test* and shared base classes do not)"""
        self._symbols(path)
        for i, n in self._in_file[path]:
            if n.get('_callable_class'):
                line = {i} | self._bases(i)
                marks = lambda m: self._names[m].union(*(self._names[a] for a in self._calls[m] if self.nodes[a].get('_callable_class')))      # also @Mine, itself marked @Test
                if any(marks(m) & TESTS for c in line for m in self._members[c]) or any('testcase' in self._names[c] for c in line):           # JUnit 3
                    return True
        return False

    # ---------------------------------------------------------------- the file graph
    def _file_edges(self):
        self.users = collections.defaultdict(dict)       # file -> {file that depends on it: relation}
        self.needs = collections.defaultdict(set)        # file -> files it depends on
        self.outside = collections.defaultdict(set)      # file -> names of outside types it uses
        self._symbols('')
        thrown = {i for i, n in self.nodes.items() if n.get('_callable_class')
                  and any(_last(self.nodes[b].get('label', '')).endswith(('exception', 'error', 'throwable')) for b in self._bases(i))}
        for l in self.links:
            rel = l['relation']
            if rel not in DEPENDS:
                continue
            s, t = self.nodes[l['source']], self.nodes[l['target']]
            a, b = s.get('source_file'), t.get('source_file')
            if a and not b:
                self.outside[a].add(_last(t.get('label', '')))
            if not a or not b or a == b:
                continue
            if rel == 'dispatches_to' and '/src/test/' in '/' + b:
                continue
            self.users[b].setdefault(a, rel)
            self.needs[a].add(b)
            if rel in DERIVES and '/src/test/' not in '/' + a and l['source'] not in thrown:
                # who holds the base type may be running this subtype (it was injected). In the tests nothing is injected:
                # a stand-in or a derived fixture only runs where it is named. Exceptions are thrown, not injected.
                self.users[a].setdefault(b, 'implemented_by')
        self._written_names()
        makers = {l['source'] for l in self.links if l['relation'] == 'references' and _last(self.nodes[l['target']].get('label', '')) == 'bean'
                  and not self.nodes[l['target']].get('source_file')}
        for l in self.links:
            if l['source'] in makers and l.get('context') == 'return_type':
                a, b = self.nodes[l['source']]['source_file'], self.nodes[l['target']].get('source_file')
                if b and a != b:
                    self.users[a].setdefault(b, 'made_by')       # who is given the type gets what this configuration built

    def _written_names(self):
        """java: a class of the same package, or an imported one, whose name stands in the code (comments and strings left out)"""
        self.clients = {}                                # file -> the client library it imports
        self.dropped = {}                                # file -> {(name of a call Graphify makes no link for, on some object?)}
        by_name, java, package = {}, [], {}
        for f in self.files:
            for k in ('/src/main/java/', '/src/test/java/'):
                if f.endswith('.java') and k in '/' + f:
                    name = ('/' + f).split(k, 1)[1][:-5].replace('/', '.')
                    by_name[name] = f
                    package[f] = name.rpartition('.')[0]
                    java.append(f)
        for f in java:
            try:
                with open(os.path.join(self.root, f), encoding='utf-8', errors='replace') as h:
                    code = _NOT_CODE.sub(' ', h.read())
            except OSError:
                continue
            self.dropped[f] = {(n, bool(dot)) for dot, n in _CALL.findall(code) if n in DROPPED}
            words = set(_WORD.findall(code))
            seen = {f'{package[f]}.{w}' for w in words}
            for imp in _IMPORT.findall(code):
                self.clients.update({f: c.rstrip('.') for c in CLIENTS if imp.startswith(c)})
                seen |= {f'{imp[:-2]}.{w}' for w in words} if imp.endswith('.*') else {imp, imp.rpartition('.')[0]}
            for name in seen & by_name.keys():
                b = by_name[name]
                if b != f and b not in self.needs[f]:
                    self.users[b].setdefault(f, 'names')
                    self.needs[f].add(b)

    @functools.cached_property
    def links_beside(self):
        from .affected_links import Links
        return Links(self.root, self.files, self.tests)

    def module_of(self, path):
        best = '.' if '.' in self.modules and path.startswith('src/') else None
        for d in self.modules:
            if path.startswith(d + '/') and (best is None or len(d) > len(best)):
                best = d
        return best

    def _reach(self, starts, step):
        prev = {s: None for s in starts}
        todo = collections.deque(starts)
        while todo:
            x = todo.popleft()
            for y in sorted(step(x)):
                if y not in prev:
                    prev[y] = x
                    todo.append(y)
        return prev

    def _test_side(self, path):
        """the tests' own code: under src/test, or the main code of a module only tests use"""
        return '/src/test/' in '/' + path or self.module_of(path) in self.tools

    def _dropped_calls(self, x):
        """methods that x may call by one of the DROPPED names: of its own class and the ones above it, or of a class its file uses"""
        f = self.nodes[x].get('source_file')
        calls = self.dropped.get(f)
        if not calls or self.nodes[x].get('_callable_class'):
            return set()
        owner, bare, on = self._owner.get(x), {n for n, dot in calls if not dot}, {n for n, dot in calls if dot}
        own = {m for c in ({owner} | self._bases(owner) if owner else ()) for m in self._members[c] if _last(self.nodes[m].get('label', '')) in bare | on}
        return (own | {m for b in self.needs[f] for m, n in self._in_file[b] if _last(n.get('label', '')) in on}) - {x}

    def _used_by_test(self, test):
        """outside types named by the methods a test class really runs: its own, the helpers they call, and the lifecycle methods it inherits"""
        self._symbols(test)
        todo = [i for i, n in self._in_file[test]]
        seen, names, files = set(todo), set(), {test}
        while todo:
            x = todo.pop()
            names |= self._names[x]
            nxt = {y for y in self._calls[x] | self._dropped_calls(x) if self._test_side(self.nodes[y].get('source_file') or '')}
            if self.nodes[x].get('_callable_class'):
                for base in self._bases(x):
                    if self._test_side(self.nodes[base].get('source_file') or ''):
                        names |= self._names[base] & CONTEXT      # a helper's field is not a use of it
                        nxt |= {m for m in self._members[base] if self._names[m] & LIFECYCLE}
                        files.add(self.nodes[base]['source_file'])
            nxt = {y for y in nxt if not self.nodes[y].get('_callable_class') or y in seen}
            todo += nxt - seen
            seen |= nxt
        files |= {self.nodes[x]['source_file'] for x in seen}
        return names | {self.clients[f] for f in files & self.clients.keys()}, seen

    def _apps(self):
        """door: module -> {test: what it goes in by} · context: module -> tests that share its started context · crossing: tests that run 2+ services"""
        main = {f: self.module_of(f) for f, names in self.outside.items() if names & (APP_CLASS | APP_START) and '/src/main/' in '/' + f and self.module_of(f)}
        self.app_files = {f: m for f, m in main.items() if self.outside[f] & APP_CLASS}
        holders = {self.module_of(f) for f in self.files if '/src/main/' in '/' + f} - {None}         # a module of tests only is built into nothing
        # code that starts one for others (a helper of the tests, or of the services) is not an application itself
        self.app_files.update({f: m for f, m in main.items() if any(_last(n.get('label', '')) == 'main' for _, n in self._in_file[f])
                               and not any(m in self.built_from(o) for o in holders if o != m)})
        self.tools = {m for m in self.modules if self._test_tool(m)}
        self.door, self.context, self.crossing = collections.defaultdict(dict), collections.defaultdict(set), set()
        known = DOOR | set(self.clients.values())
        for t in self.tests:
            names, seen = self._used_by_test(t)
            files = {self.nodes[x]['source_file'] for x in seen}
            named = {self.app_files[y] for x in files for y in self.needs[x] if y in self.app_files}
            own, every = self.module_of(t), set(self.app_files.values())
            into = named | {own} & every
            if names & CONTEXT:
                for m in named | {own}:
                    self.context[m].add(t)
            if names & known:
                for m in (into or every) | {own}:            # it calls an address and names no application we know: it may be any of them
                    self.door[m][t] = sorted(names & known)
            # `@SpringBootTest(classes = …)` starts what it names too · a service and the library it is built from are one
            if names & (known | CONTEXT) and len({m for m in into if self.carries(m) & into == {m}}) > 1:
                self.crossing.add(t)

    def built_from(self, module, scopes=_SCOPES[1:]):
        """modules whose main code is part of this module's application, itself included"""
        out, todo = set(), [module]
        while todo:
            m = todo.pop()
            if m in out:
                continue
            out.add(m)
            todo += [d for d, s in self.modules[m]['deps'].items() if s in scopes]
        return out

    def carries(self, module):
        """modules whose tests all rest on this one: built from it, or (a module only tests use) depending on it. Itself included."""
        if not self._test_tool(module):
            return {m for m in self.modules if module in self.built_from(m)}
        out = {module}
        while True:
            more = {m for m, i in self.modules.items() if m not in out and set(i['deps']) & out}
            if not more:
                return out
            out |= more

    def shaped_by(self, module):
        """modules whose tests may turn when this one's pom changes: whatever inherits, imports or is listed by it, and all that carry those"""
        out, todo = set(), [module]
        while todo:
            m = todo.pop()
            if m not in out:
                out.add(m)
                todo += [d for d, i in self.modules.items() if m in i['under']]
        return set().union(*map(self.carries, out))

    def contract(self):
        """test -> why it is a contract test: named by the caller · uses two services · tests a library two services are built from"""
        out = {t: '정해 둔 계약 시험' for t in self.tests if class_name(t) in self.contract_extra}
        out.update({t: '두 서비스 이상을 함께 띄움' for t in self.crossing})
        apps = set(self.app_files.values())
        for m in self.modules:
            if sum(1 for a in apps - {m} if m in self.built_from(a)) >= 2:
                out.update({t: '여러 서비스가 함께 쓰는 약속의 시험' for t in self.tests if self.module_of(t) == m})
        return out

    # ---------------------------------------------------------------- what changed
    def _names_file(self, path):
        base = path.rsplit('/', 1)[-1]
        out = set()
        for t in self.files:
            if '/src/test/' in '/' + t and t.endswith('.java'):
                try:
                    with open(os.path.join(self.root, t), encoding='utf-8', errors='replace') as f:
                        if base in f.read():
                            out.add(t)
                except OSError:
                    pass
        return out

    def _place(self, path):
        """-> ('graph' | 'module' | 'build' | 'all' | 'named', why)"""
        m = self.module_of(path)
        base = path.rsplit('/', 1)[-1]
        if base in ('pom.xml', 'mvnw') or path.startswith('.mvn/') or base.endswith(('.gradle', '.gradle.kts')):
            return ('build', '빌드 설정') if m else ('all', '전체 빌드 설정')
        if m is None:
            if re.search(r'(^|/)src/(main|test)/java/.+\.java$', path):        # its tests are not among ours: any list would look complete and be wrong
                if not os.path.exists(os.path.join(self.root, path)):               # its module went or moved with it: who was built from it is not known any more
                    return 'all', '없어진 모듈의 코드'
                raise ValueError(f'맨 위 빌드 파일이 묶지 않은 자바 코드예요. 이 도구로는 고를 수 없으니 그 폴더의 시험을 모두 돌리고, 함께 고친 다른 파일은 이 파일을 빼고 따로 물어 주세요: {path}')
            return 'named', '시험이 있는 모듈 밖의 파일'
        rel = path if m == '.' else path[len(m) + 1:]
        if rel.startswith(('src/main/resources/', 'src/test/resources/')):
            return 'module', 'SQL 이행' if base.endswith('.sql') else '자원 · 설정 파일'
        if self._test_tool(m) and rel.startswith('src/main/'):
            return 'module', '공용 시험 도구'
        if rel.startswith('src/') and base.endswith('.java'):
            return ('graph', '') if path in self.files else ('module', '지웠거나 그래프에 없는 파일')
        return ('named', '문서') if base.endswith(DOCS) else ('module', '그래프가 모르는 파일')

    def _test_tool(self, module):
        """a module others use only to test, or that only such modules are built from (an application other tests start is not one)"""
        if module in self.app_files.values():
            return False
        by = [(m, i['deps'][module]) for m, i in self.modules.items() if module in i['deps']]
        return bool(by) and all(s == 'test' or self._test_tool(m) for m, s in by)

    def select(self, changes, level='file', scope='graph', context=False, specs='changed'):
        """changes: [{'path', 'status', 'lines': [int] | None}] · scope: service (① every test of the changed modules) | graph (②)
        context: also every test that merely shares the started application (almost everything, where the suite shares one context)
        specs: changed (tests that write the number of a requirement whose text changed) | same (also the other tests of the requirements
        the reached tests write) | off
        -> {'tests': {file: [{'code', 'why', 'path'}]}, 'widened': [...], 'unmatched': [...], 'reached': {file: [the file it was reached from, hops]}}"""
        picked, widened, unmatched, reached = collections.defaultdict(list), [], [], {}
        def add(t, code, why, path=()):
            picked[t].append({'code': code, 'why': why, 'path': list(path)})
        def reach(prev):
            hops = {}
            for f, came in prev.items():                    # breadth first: whoever it came from is already counted
                hops[f] = hops.get(came, -1) + 1
                if f not in reached or hops[f] < reached[f][1]:
                    reached[f] = [came, hops[f]]
        def widen(mods, path, why):
            hit = {t for t in self.tests if self.module_of(t) in mods} | {t for m in mods for by in (self.door, self.context) for t in by.get(m, ())}
            widened.append({'file': path, 'why': why, 'modules': sorted(mods), 'tests': len(hit)})
            for t in sorted(hit):
                add(t, 'widened', f'넓힘 — {why}', [path])
        def doors(m, p):
            apps = [a for a in {*self.app_files.values(), *self.door} if m in self.built_from(a)]
            for a in apps:
                for t, by in self.door[a].items():
                    add(t, 'door', '앱의 문으로 들어감 — ' + ' · '.join(by), [p])
            return apps
        for c in changes:
            p = c['path']
            kind, why = self._place(p)
            m = self.module_of(p)
            reach({p: None})
            if kind == 'all':
                widen(set(self.modules), p, why)
            elif kind in ('module', 'build'):
                widen(self.carries(m) if kind == 'module' else self.shaped_by(m), p, why)
            elif kind == 'named':
                hit = self._names_file(p)
                for t in self._reach(hit, lambda x: self.users[x]):
                    if t in self.tests:
                        add(t, 'reads_file', '시험이 이 파일을 이름으로 읽음', [p])
                told = self.links_beside.touched(p, c.get('lines')) if specs != 'off' and p.endswith('.md') else ()
                for n in sorted(told):
                    for t in self.links_beside.checked_by.get(n, ()):
                        add(t, 'spec', f'바뀐 요구사항의 번호가 적힌 시험 — {n}', [p])
                if not hit and not any(self.links_beside.checked_by.get(n) for n in told):
                    unmatched.append({'file': p, 'why': why})
            elif scope == 'service':
                mods = self.carries(m) if '/src/main/' in '/' + p else {m}                       # a library: of every service built from it
                hit = [p] if p in self.tests else [t for t in self.tests if self.module_of(t) in mods]
                for t in hit:
                    add(t, 'service', '바뀐 서비스의 시험', [p])
                apps = doors(m, p) if '/src/main/' in '/' + p else ()        # a test of another module may start this application, or share it started
                for t in {t for a in apps for t in self.context[a]}.difference(hit):
                    add(t, 'context', '앱을 띄워 나눠 씀', [p])
                if not hit and not any(self.door[a] or self.context[a] for a in apps):
                    unmatched.append({'file': p, 'why': '이 파일이 든 모듈에 시험이 없음'})
            else:
                prev = self._reach([p], lambda x: self.users[x]) if level == 'file' or c.get('lines') is None else self._method_reach(p, c['lines'])
                hit = [f for f in prev if f in self.tests]
                reach(prev)
                for t in hit:
                    path, x = [], t
                    while x is not None:
                        path.append(x)
                        x = prev[x]
                    add(t, *(('changed_test', '바뀐 시험') if t == p else ('depends', '의존')), path)
                if '/src/main/' in '/' + p:
                    apps = doors(m, p)
                    for a in apps:
                        for t in self.context[a] if context else ():
                            add(t, 'context', '앱을 띄워 나눠 씀', [p])
                    if not hit and not any(self.door[a] for a in apps):       # only the framework calls it: the door tests are the ones that can run it
                        widen(self.carries(m), p, '이 파일에 닿는 시험을 찾지 못함')
                elif not hit:
                    unmatched.append({'file': p, 'why': '시험 쪽 파일인데 이것을 쓰는 시험을 찾지 못함'})
        if specs == 'same':
            L = self.links_beside
            near = {n for t, ws in picked.items() if any(w['code'] in ('changed_test', 'depends') for w in ws) for n in L.of_test.get(t, ())}
            for n in sorted(L.same_requirement(near) - near):
                for t in L.checked_by.get(n, ()):
                    if t not in picked:
                        add(t, 'spec', f'닿은 시험과 같은 요구사항 — {n}')
        for t, why in self.contract().items():
            add(t, 'contract', f'계약 — {why}')
        return {'tests': dict(picked), 'widened': widened, 'unmatched': unmatched, 'reached': reached}

    # ---------------------------------------------------------------- narrower: by method (measured, not the default)
    def _symbols(self, path):
        if not hasattr(self, '_syms'):
            many = lambda: collections.defaultdict(set)
            self._syms, self._in_file = collections.defaultdict(list), collections.defaultdict(list)
            self._members, self._into, self._calls, self._names, self._owner = many(), many(), many(), many(), {}
            for n in self.nodes.values():
                loc = n.get('source_location') or ''
                if n.get('_callable') and loc[1:].isdigit():
                    self._syms[n['source_file']].append((int(loc[1:]), n['id']))
                    self._in_file[n['source_file']].append((n['id'], n))
                    for u in (n.get('metadata') or {}).get('unresolved_calls', ()):
                        self._names[n['id']].add((u.get('receiver_type') or '').lower())
            for l in self.links:
                s, t, rel = l['source'], l['target'], l['relation']
                if rel in PARTS:
                    self._members[s].add(t)
                    self._owner[t] = s
                elif rel in CALLS:
                    if self.nodes[t].get('source_file'):
                        self._into[t].add(s)
                        self._calls[s].add(t)
                    else:
                        self._names[s].add(_last(self.nodes[t].get('label', '')))
            for v in self._syms.values():
                v.sort()
        return self._syms[path]

    def _method_reach(self, path, lines):
        """files reached when only the methods holding these lines changed. A line outside any method counts as the whole class."""
        syms = self._symbols(path)
        try:
            with open(os.path.join(self.root, path), encoding='utf-8', errors='replace') as f:
                text = f.read().split('\n')
        except OSError:
            text = []
        indent = lambda s: len(s) - len(s.lstrip())
        seeds = set()
        for ln in lines:
            row = text[ln - 1] if 0 < ln <= len(text) else ''
            here = [i for s, i in syms if s <= ln]
            if not here:
                if row.strip() and not row.startswith(('import ', 'package ')):
                    seeds |= {i for _, i in syms}
                continue
            start = next(s for s, i in reversed(syms) if i == here[-1])
            if row.strip() and not row.strip().startswith(('}', ')')) and ln != start and indent(row) <= indent(text[start - 1]):
                seeds |= {i for _, i in syms}            # a field, an annotation, the class line
            else:
                seeds.add(here[-1])
        prev, out = {s: None for s in seeds}, {path: None}
        todo = collections.deque(seeds)
        while todo:
            x = todo.popleft()
            nxt = set(self._into[x])
            if self.nodes[x].get('_callable_class'):
                nxt |= {m for m in self._members[x] if self.nodes[m].get('_callable')}
            owner = self._owner.get(x)
            if owner and self.nodes[owner].get('_callable_class'):
                for base in self._bases(owner):                       # callers bound to the method this one overrides
                    nxt |= {m for m in self._members[base] if self.nodes[m].get('label') == self.nodes[x].get('label')}
            for y in nxt:
                if y in prev:
                    continue
                prev[y] = x
                todo.append(y)
                fy, fx = self.nodes[y].get('source_file'), self.nodes[x].get('source_file')
                if fy and fy not in out:
                    out[fy] = fx if fx != fy else None
        return out

    def _bases(self, cls):
        if not hasattr(self, '_base'):
            self._base = collections.defaultdict(set)
            for l in self.links:
                if l['relation'] in DERIVES:
                    self._base[l['source']].add(l['target'])
        return set(self._reach([cls], lambda x: self._base[x])) - {cls}

# ---------------------------------------------------------------- git · maven

def changed(repo, base, head='HEAD'):
    """[{'path', 'status', 'lines'}] of base..head. lines are the new side's line numbers (for a pure deletion, its two neighbours)."""
    out = subprocess.run(['git', '-C', str(repo), '-c', 'core.quotepath=false', 'diff', '--no-renames', '--no-color', '--no-ext-diff', '-U0', base, head],
                         capture_output=True, encoding='utf-8', check=True, errors='replace').stdout
    names = subprocess.run(['git', '-C', str(repo), 'diff', '--no-renames', '--name-status', '-z', base, head], capture_output=True, encoding='utf-8', errors='replace', check=True).stdout.split('\0')
    lines, cur = collections.defaultdict(list), None
    for l in out.split('\n'):
        if l.startswith('+++ '):
            cur = l[6:].rstrip('\t') if l.startswith('+++ b/') else None
        elif l.startswith('@@ ') and cur:
            a, _, n = l.split(' ')[2][1:].partition(',')
            a, n = int(a), int(n or 1)
            lines[cur] += range(a, a + n) if n else [a, a + 1]
    return [{'path': p, 'status': s, 'lines': lines.get(p)} for s, p in zip(names[0::2], names[1::2]) if p]

def maven_args(imp, tests):
    """the arguments that run just these tests ([] = everything, None = nothing to run). `-am` alone would also run the tests of
    every module underneath, so the classes are always named."""
    if not tests:
        return None
    if set(tests) >= imp.tests:
        return []
    mods = sorted({imp.module_of(t) for t in tests})
    where = [] if mods == ['.'] else ['-pl', ','.join(mods), '-am']
    return where + ['-Dtest=' + ','.join(sorted(class_name(t) for t in tests)), '-Dsurefire.failIfNoSpecifiedTests=false']

MARK, KEEP, IN_USE = '.affected-tests', 3, 3600      # only a folder with this mark is ever emptied · graphs kept per repository · seconds

def graph_at(repo, commit, work, log=print):
    """Graphify's graph of one commit, in a folder of its own under `work` (never the shared graph). -> (graph.json, source root)
    A commit already read is used again. The sources and graphs of older commits are removed, the last KEEP stay."""
    from .atlas import _alone
    from .pipeline import run_graphify, snapshot
    from .repos import commit_of
    sha, work = commit_of(repo, commit), Path(work).expanduser()
    if not sha:
        raise ValueError(f'커밋을 찾지 못했어요: {commit}')
    if work.exists() and any(work.iterdir()) and not (work / MARK).is_file():
        raise ValueError(f'이 도구가 만든 폴더가 아니라서 쓰지 않았어요: {work}')
    work.mkdir(parents=True, exist_ok=True)
    os.chmod(work, 0o700)                                # it keeps copies of the code
    (work / MARK).touch()
    with _alone(work):
        d = work / sha[:12]
        src, graph = d / 'src', d / 'gfy' / 'graphify-out' / 'graph.json'
        if not (d / 'DONE').is_file():                   # also what is left of a run that was cut off
            shutil.rmtree(d, ignore_errors=True)
            snapshot(repo, sha, src)
            run_graphify(src, d / 'gfy', log=log)
            (d / 'DONE').touch()
        os.utime(d)
        old = sorted((x for x in work.iterdir() if x.is_dir() and re.fullmatch('[0-9a-f]{12}', x.name)), key=lambda x: -x.stat().st_mtime)[KEEP:]
        for x in old:
            if time.time() - x.stat().st_mtime > IN_USE:         # someone may still be reading a newer one
                shutil.rmtree(x, ignore_errors=True)
    return graph, src

def report(imp, changes, **kw):
    """select() as JSON for tools and people (format affected-tests/1), masked. Lists are in the order nearest first, then by name."""
    r, L = imp.select(changes, **kw), imp.links_beside
    tests = []
    for t, whys in r['tests'].items():
        whys = sorted(whys, key=lambda w: (REASONS.index(w['code']), len(w['path']), w['why']))
        first = whys[0]
        tests.append({'test': class_name(t), 'file': t, 'module': imp.module_of(t), 'code': first['code'], 'why': first['why'], 'path': first['path'],
                      'hops': len(first['path']) - 1 if first['code'] in ('changed_test', 'depends') else None,
                      'also': [w for w in dict.fromkeys(w['why'] for w in whys[1:]) if w != first['why']],         # texts: the picture shows them as they are
                      'codes': list(dict.fromkeys(w['code'] for w in whys)),
                      'numbers': sorted(L.of_test.get(t, ()))})
    tests.sort(key=lambda t: (REASONS.index(t['code']), t['hops'] or 0, t['test']))
    asked = {c['path'] for c in changes}
    code = sorted(({'file': f, 'from': came, 'hops': hops} for f, (came, hops) in r['reached'].items()
                   if hops and f not in asked and not '/src/test/' in '/' + f), key=lambda x: (x['hops'], x['file']))
    return _masked({'format': FORMAT, 'ok': True, 'selected': len(tests), 'all': len(imp.tests),
            'changed': [c['path'] for c in changes],         # paths only: the relation picture (docs/CONTRACT.md, `scopes`) reads this list
            'files': [{'file': c['path'], 'status': c.get('status') or 'M', 'module': imp.module_of(c['path'])} for c in changes],
            'code': code, 'tables': _tables(L, r['reached'], asked), 'specs': _specs(L, tests, changes),
            'tests': tests, 'widened': r['widened'], 'unmatched': r['unmatched'], 'maven': maven_args(imp, r['tests'])})

def _masked(x):
    if isinstance(x, str):
        return mask(x)
    if isinstance(x, dict):
        return {k: _masked(v) for k, v in x.items()}
    return [_masked(v) for v in x] if isinstance(x, (list, tuple)) else x

def _tables(L, reached, asked):
    """tables whose SQL changed, then the ones the changed or reached files (tests left out) name, with the nearest such file"""
    out = {}
    for f, (_, hops) in sorted(reached.items(), key=lambda x: (x[1][1], x[0])):
        if '/src/test/' in '/' + f:
            continue
        for t in sorted(L.tables_of(f)):
            out.setdefault(t, {'table': t, 'code': 'changed' if f in asked and f.endswith('.sql') else 'named', 'hops': hops, 'by': []})['by'].append(f)
    for t in out.values():
        t['defined_in'] = sorted(L.defined[t['table']])
        t['used_by'] = sorted(f for f in L.used_by[t['table']] if '/src/test/' not in '/' + f)
    return list(out.values())

def _specs(L, tests, changes):
    """requirements whose text changed, then the ones the reached tests write the number of. A widened or a door test says nothing about which"""
    told = {n for c in changes if c['path'].endswith('.md') for n in L.touched(c['path'], c.get('lines'))}
    by = collections.defaultdict(list)
    for t in tests:
        if t['code'] in ('changed_test', 'depends', 'spec', 'reads_file'):
            for n in t['numbers']:
                by[n].append(t)
    out = []
    for q in L.requirements:
        ns = [n for n in q['numbers'] if n in told or n in by]
        if ns:
            hit = {t['test']: t['hops'] for n in ns for t in by.get(n, ())}
            out.append({'spec': q['spec'], 'requirement': q['title'], 'line': q['line'], 'code': 'changed' if told & set(ns) else 'tested',
                        'hops': min((h for h in hit.values() if h is not None), default=None), 'numbers': ns, 'tests': sorted(hit),
                        'untested': [n for n in q['numbers'] if not L.checked_by.get(n)]})
    return sorted(out, key=lambda x: (x['code'] != 'changed', x['hops'] is None, x['hops'] or 0, x['spec'], x['line']))

def to_md(r):
    base = lambda p: p.rsplit('/', 1)[-1]
    if r.get('head'):
        out = [f"{r['repo']} · {(r['base'] or '고른 파일')[:10]} → {r['head'][:10]}", '']
    else:
        out = []
    out += [f"돌릴 시험 {r['selected']} / 전체 {r['all']} · 바뀐 파일 {len(r['changed'])} · 닿은 코드 {len(r['code'])} · 테이블 {len(r['tables'])} · 요구사항 {len(r['specs'])}", '']
    for w in r['widened']:
        out.append(f"- 넓힘: `{w['file']}` — {w['why']} → {', '.join(w['modules'])} 의 시험 {w['tests']}개")
    for u in r['unmatched']:
        out.append(f"- 고르지 못함: `{u['file']}` — {u['why']}, 이 파일을 읽는 시험이 없음")
    out += ['', '| 시험 | 고른 까닭 | 이어진 길 |', '|---|---|---|']
    for t in r['tests']:
        out.append(f"| `{t['test'].rsplit('.', 1)[-1]}` | {t['why']} | {' → '.join(base(x) for x in t['path']) if t['code'] == 'depends' else ''} |")
    m = r['maven']
    out += ['', '돌릴 것이 없습니다.' if m is None else '`mvn verify ' + ' '.join(m) + '`']
    return '\n'.join(out)

def main(argv=None):
    from .paths import home
    from .repos import adhoc, commit_of
    p = argparse.ArgumentParser(prog='affected-tests', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--path', required=True, help='the repository'); p.add_argument('--name')
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument('--base', help='git ref before the change'); what.add_argument('--file', action='append', help='a changed file (repeatable)')
    p.add_argument('--head', default='HEAD', help='git ref after the change (default: HEAD, what is not committed is not seen)')
    p.add_argument('--level', default='file', choices=['file', 'method']); p.add_argument('--scope', default='graph', choices=['graph', 'service'])
    p.add_argument('--context', action='store_true', help='also every test that shares the started application')
    p.add_argument('--specs', default='changed', choices=['changed', 'same', 'off'], help='tests added because of the requirement numbers they write')
    p.add_argument('--contract', action='append', help='a test class that must always run (repeatable)')
    p.add_argument('--graph', help='a Graphify graph.json made already'); p.add_argument('--src', help='with --graph: the sources it was made from')
    p.add_argument('--work', help='where to build the graph (default: a folder beside the shared graph, affected-tests/<name>). A folder with something else in it is refused'); p.add_argument('--md', action='store_true')
    a = p.parse_args(argv)
    repo, t0 = adhoc(a.path, a.name, a.head), time.time()
    def fail(why):
        print(json.dumps({'format': FORMAT, 'ok': False, 'repo': repo['repo'], 'error': mask(why)}, ensure_ascii=False))
        return 1
    base = commit_of(repo['path'], a.base) if a.base else None
    if not repo['commit'] or (a.base and not base):
        return fail(f"커밋을 찾지 못했어요: {a.base if repo['commit'] else repo['ref']}")
    try:
        graph, src = (a.graph, a.src or a.path) if a.graph else graph_at(repo['path'], repo['commit'], a.work or home().parent / 'affected-tests' / repo['repo'], log=lambda *x: None)
        t1 = time.time()
        imp = Impact(graph, str(src), a.contract or ())
    except (OSError, ValueError, RuntimeError, ET.ParseError, subprocess.SubprocessError, tarfile.TarError) as e:
        return fail(f'그래프를 만들거나 읽지 못했어요: {e}')
    if not imp.tests:                                    # an empty list would read as "nothing to run"
        return fail('메이븐의 자바 시험을 찾지 못했어요. 이 저장소에는 아직 쓸 수 없어요.')
    lost = sorted(set(a.contract or ()) - {class_name(t) for t in imp.tests})
    if lost:                                             # a mistyped name would leave out a test that must always run
        return fail(f"계약 시험으로 정한 클래스를 찾지 못했어요: {', '.join(lost)}")
    changes = [{'path': f, 'status': 'M', 'lines': None} for f in a.file or ()] or changed(repo['path'], base, repo['commit'])
    try:
        r = report(imp, changes, level=a.level, scope=a.scope, context=a.context, specs=a.specs)
    except ValueError as e:
        return fail(str(e))
    r.update(repo=repo['repo'], base=base, head=repo['commit'], rule={'level': a.level, 'scope': a.scope, 'specs': a.specs, 'context': a.context},
             seconds={'graph': round(t1 - t0, 1), 'pick': round(time.time() - t1, 2)})
    sys.stdout.write((to_md(r) if a.md else json.dumps(r, ensure_ascii=False, indent=1)) + '\n')
    return 0

if __name__ == '__main__':
    sys.exit(main())
