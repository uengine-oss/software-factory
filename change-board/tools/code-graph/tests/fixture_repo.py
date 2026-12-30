"""A small synthetic project (and a second one that shares its database) built as real git repos for the tests.

alpha: python + js code, one SQL migration with two tables (one foreign key), an OpenSpec spec with a requirement that names
       code / a table / a test, an open change, an archived change that was merged by a PR merge commit, a vendored library
       and a file that holds a secret and a mail address in a comment.
beta:  a second repo whose code names alpha's table (a shared database) — the cross-project link.
"""
import subprocess, textwrap
from pathlib import Path

def _git(d, *a, env=None):
    subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@example.com', *a], check=True, capture_output=True, env=env)

def _w(root, rel, text):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(text).lstrip('\n'), encoding='utf-8')

def make_alpha(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _git(root, 'init', '-q', '-b', 'main')
    _w(root, 'server/agenda.py', '''
        """약속 알림 문구를 만들고 약속을 저장한다."""
        # contact: kim.owner@example.com   api_key = "sk-live-AbCdEf0123456789ZzYyXx"

        def reminder_text(item, lang):
            who = ', '.join(item.get('people', []))
            when = item.get('when') or ''
            return f"{when} {who}".strip()

        def save_agenda_item(db, item):
            db.execute("insert into pro_agenda_items (id, title) values (?, ?)", (item['id'], item['title']))

        class AgendaStore:
            def __init__(self, db):
                self.db = db

            def load_reminders(self, item_id):
                return self.db.execute("select * from pro_agenda_reminders where item_id = ?", (item_id,))
    ''')
    _w(root, 'server/lease.js', '''
        const sweepEveryMs = 30000
        function startSweep(db) {
          if (!db) return null
          return setInterval(() => db.sweep(), sweepEveryMs)
        }
        module.exports = { startSweep }
    ''')
    _w(root, 'server/sweep.js', '''
        function startSweep(queue) {
          const timer = setInterval(() => queue.flush(), 1000)
          return timer
        }
        module.exports = { startSweep }
    ''')
    _w(root, 'server/sql/001_agenda.sql', '''
        create table pro_agenda_items (
          id text primary key,
          title text not null
        );
        create table pro_agenda_reminders (
          id serial primary key,
          item_id text references pro_agenda_items(id),
          at timestamptz
        );
    ''')
    _w(root, 'tests/test_agenda.py', '''
        from server.agenda import reminder_text

        def test_reminder_text():
            assert reminder_text({'when': '내일', 'people': ['a']}, 'ko') == '내일 a'
    ''')
    _w(root, 'web/vendor/big.min.js', 'function vendoredThing(){return 1}\n' + 'var a=1;' * 50)
    _w(root, 'openspec/specs/agenda-reminders/spec.md', '''
        # agenda-reminders

        ## Purpose
        약속 알림.

        ## Requirements

        ### Requirement: 그때가 되면 그 약속의 사람에게 알린다
        약속 시각이 되면 `reminder_text()` 가 만든 문구를 `server/agenda.py` 가 보낸다. 약속은 `pro_agenda_items` 에 저장된다.

        #### Scenario: 시각이 됨
        - **WHEN** 약속 시각이 된다
        - **THEN** 사람에게 알림이 간다. 시험은 `tests/test_agenda.py`.

        ### Requirement: 아직 구현하지 않은 약속
        이 요구의 코드는 아직 없다.
    ''')
    _w(root, 'openspec/specs/orphan-cap/spec.md', '''
        # orphan-cap

        ## Purpose
        코드도 시험도 이어지지 않은 스펙.

        ## Requirements

        ### Requirement: 누구도 구현하지 않은 약속
        이 요구는 어떤 파일 · 테이블 이름도 말하지 않는다.
    ''')
    _w(root, 'openspec/changes/lease-fix/proposal.md', '''
        # 서버를 켤 때 DB 가 없으면 startSweep 이 멈추는 문제

        ## 요청
        `server/lease.js` 의 `startSweep` 이 DB 없이 켜지면 어떻게 되는지.
    ''')
    _w(root, 'openspec/changes/lease-fix/specs/agenda-reminders/spec.md', '''
        ## ADDED Requirements

        ### Requirement: DB 가 없어도 서버는 켜진다
        서버는 DB 없이도 켜지고 정리 작업만 건너뛴다.
    ''')
    _w(root, 'openspec/changes/archive/2026-12-01-agenda-reminders/proposal.md', '''
        # 약속 알림

        ## 요청
        약속 시각에 알림을 보낸다. `server/agenda.py` · `pro_agenda_items`.
    ''')
    _w(root, 'openspec/changes/archive/2026-12-01-agenda-reminders/specs/agenda-reminders/spec.md', '''
        ## ADDED Requirements

        ### Requirement: 그때가 되면 그 약속의 사람에게 알린다
        약속 시각이 되면 알린다.
    ''')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'init')
    # a feature branch merged by a PR-style merge commit: change agenda-reminders touches server/agenda.py
    _git(root, 'checkout', '-q', '-b', 'feat/agenda-reminders')
    _w(root, 'server/agenda.py', (root / 'server/agenda.py').read_text(encoding='utf-8') + '\n\ndef cancel_agenda_item(db, item_id):\n    db.execute("delete from pro_agenda_items where id = ?", (item_id,))\n')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'agenda: cancel')
    _git(root, 'checkout', '-q', 'main')
    _git(root, 'merge', '-q', '--no-ff', 'feat/agenda-reminders', '-m', 'Merge pull request #7 from org/feat/agenda-reminders')
    return root

def make_beta(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _git(root, 'init', '-q', '-b', 'main')
    _w(root, 'src/report.js', '''
        async function loadAgendaTitles(sb) {
          const { data } = await sb.from('pro_agenda_items').select('title')
          return data
        }
        module.exports = { loadAgendaTitles }
    ''')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'init')
    return root
