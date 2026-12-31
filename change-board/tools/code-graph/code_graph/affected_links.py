"""What stands beside the code: which numbered requirement a test says it checks, and which tables a file writes the name of.

    numbers    a heading that says it is a scenario or a requirement and starts with a number of its own (`#### Scenario: cart-total-001-S2 ...`),
               in any Markdown file under a `specs` folder (documents of changes still being worked on are left out). A numbered heading that
               does not say so (a decision, an attempt, a note) links nothing
    tests      the test files that write that number (`@Scenario("cart-total-001-S2")`, a display name, a comment)
    tables     the tables the SQL files of the repository create or alter, and the files whose SQL text names them

Only sameness is looked at: the same number, the same table name. These links add tests and explain; nothing is ever left out because
of them, since a requirement without a number and SQL put together at run time are not seen here.
"""
import collections, os, re

_HEAD = re.compile(r'^(#{1,6})\s+(.*?)\s*$')
_LABEL = re.compile(r'^(?:Scenario|Requirement)(?: Outline)?:\s*', re.I)
_NUMBER = re.compile(r'(?<![\w-])[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*-[A-Za-z]?\d+(?![\w-])')
_DDL = re.compile(r'\b(?:create\s+table(?:\s+if\s+not\s+exists)?|alter\s+table)\s+[`"\[]?(?:\w+[`"\]]?\.[`"\[]?)?(\w+)', re.I)
_TEXT = re.compile(r'"""(.*?)"""|"((?:\\.|[^"\\\n])*)"', re.S)
_IN_SQL = re.compile(r'\b(?:from|join|into|update|table)\s+[`"\[]?(\w+)', re.I)
_WORD = re.compile(r'\w+')

def _read(root, path):
    try:
        with open(os.path.join(root, path), encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''

class Links:
    def __init__(self, root, files, tests):
        self.root, self.files, self.tests = root, files, tests
        self._specs()
        self._tables()

    # ---------------------------------------------------------------- specs
    def _specs(self):
        """self.requirements: [{'spec', 'title', 'line', 'end', 'numbers': {number: [first line, last line]}}] · by_number · of_test · checked_by"""
        self.requirements, docs = [], []
        for d, subs, names in os.walk(self.root):
            subs[:] = sorted(s for s in subs if s not in ('changes', 'archive', 'node_modules', 'target') and not s.startswith('.'))
            rel = os.path.relpath(d, self.root).replace(os.sep, '/')
            if 'specs' in rel.split('/'):
                docs += [f'{rel}/{n}' for n in sorted(names) if n.endswith('.md')]
        for doc in docs:
            self.requirements += self._numbered(doc)
        self.by_number = collections.defaultdict(list)
        for i, r in enumerate(self.requirements):
            for n in r['numbers']:
                self.by_number[n].append(i)
        self.of_test = {}
        for t in self.tests:
            hit = set(_NUMBER.findall(_read(self.root, t))) & self.by_number.keys() if self.by_number else set()
            if hit:
                self.of_test[t] = hit
        self.checked_by = collections.defaultdict(set)
        for t, ns in self.of_test.items():
            for n in ns:
                self.checked_by[n].add(t)

    def _numbered(self, doc):
        lines, heads, fence = _read(self.root, doc).split('\n'), [], False
        for i, l in enumerate(lines, 1):
            if l.lstrip().startswith('```'):
                fence = not fence
            m = None if fence else _HEAD.match(l)
            if m:
                heads.append((i, len(m.group(1)), m.group(2)))
        end = lambda k: next((a - 1 for a, lv, _ in heads[k + 1:] if lv <= heads[k][1]), len(lines))
        out, open_ = [], {}
        for k, (ln, level, title) in enumerate(heads):
            text = _LABEL.sub('', title)
            m = _NUMBER.match(text)
            scenario, requirement = title.lower().startswith('scenario'), title.lower().startswith('requirement')
            if not scenario and (m or requirement):
                open_ = {'spec': doc, 'title': text, 'line': ln, 'end': end(k), 'level': level, 'numbers': {}}
                out.append(open_)
            if m and scenario:
                if not open_ or not open_['line'] < ln <= open_['end']:
                    open_ = {'spec': doc, 'title': text, 'line': ln, 'end': end(k), 'level': level, 'numbers': {}}
                    out.append(open_)
                open_['numbers'][m.group()] = [ln, end(k)]
            elif m and requirement and re.search(r'\w-\w+-', m.group()):          # FR-001 starts again in every document: only a longer number is one of its own
                open_['numbers'][m.group()] = [ln, open_['end']]
        return [r for r in out if r['numbers']]

    def touched(self, doc, lines=None):
        """the numbers whose text holds these lines (every number of the document when the lines are not known)"""
        return {n for r in self.requirements if r['spec'] == doc for n, (a, b) in r['numbers'].items() if lines is None or any(a <= x <= b for x in lines)}

    def same_requirement(self, numbers):
        """the numbers that belong to the same requirement as these"""
        return {x for n in numbers for i in self.by_number.get(n, ()) for x in self.requirements[i]['numbers']}

    # ---------------------------------------------------------------- tables
    def _tables(self):
        """self.defined: table -> SQL files · self.uses: file -> tables"""
        self.defined, self.uses, self.used_by = collections.defaultdict(set), {}, collections.defaultdict(set)
        for f in sorted(self.files):
            if f.endswith('.sql'):
                for t in _DDL.findall(re.sub(r'--[^\n]*|/\*.*?\*/', ' ', _read(self.root, f), flags=re.S)):
                    self.defined[t.lower()].add(f)
        if not self.defined:
            return
        for f in sorted(self.files):
            if f.endswith('.sql'):
                continue
            hit = set()
            for a, b in _TEXT.findall(_read(self.root, f)):
                s = a or b
                hit |= {w.lower() for w in _WORD.findall(s) if '_' in w} & self.defined.keys()
                hit |= {w.lower() for w in _IN_SQL.findall(s)} & self.defined.keys()
            if hit:
                self.uses[f] = hit
                for t in hit:
                    self.used_by[t].add(f)

    def tables_of(self, path):
        return {t for t, fs in self.defined.items() if path in fs} if path.endswith('.sql') else self.uses.get(path, set())
