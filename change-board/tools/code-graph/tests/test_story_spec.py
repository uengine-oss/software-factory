"""(change 보드 v1.35) Spec Kit 꼴 스펙도 요구 · 시나리오 · change 의 자취로 읽는다."""
from code_graph import atlas, build as B

MAIN = """# Feature Specification: 노트 보관함

다 쓴 노트를 치워 두는 곳이다.

## User Scenarios & Testing

### User Story 1 - 노트를 보관한다 (Priority: P1)

글쓴이는 `web/box.js` 화면에서 노트를 치운다.

**Acceptance Scenarios**:

1. **Given** 노트가 있다, **When** 「보관」을 누른다, **Then** 목록에서 사라진다.

### Edge Cases

- **EC-001 연결이 끊기면?** 그대로 둔다.

## Requirements

### Functional Requirements

- **FR-001**: 노트를 보관할 수 있어야 한다.
"""
DELTA = """# Feature Specification: 노트 보관함

### User Story 1 - 노트를 보관한다 (Priority: P1) [MODIFIED]

- **FR-002** [ADDED]: 여러 개를 함께 보관할 수 있어야 한다.
"""


def test_items():
    assert [x[:3] for x in B.story_items(MAIN)] == [('US1', 'US1 노트를 보관한다', 'ADDED'), ('EC-001', 'EC-001 연결이 끊기면?', 'ADDED'),
                                                    ('FR-001', 'FR-001 노트를 보관할 수 있어야 한다.', 'ADDED')]
    assert [x[2] for x in B.story_items(DELTA)] == ['MODIFIED', 'ADDED']
    noted = MAIN.replace('(Priority: P1)', '(Priority: P1) <!-- 온 곳: first, second -->').replace('있어야 한다.', '있어야 한다. <!-- 온 곳: first -->')
    assert B.story_items(noted) == B.story_items(MAIN)      # (v1.36) 항목에 남은 change 이름은 이름이 아니다
    assert B.story_items('## Requirements\n\n### Requirement: 가\n\n#### Scenario: 나\n') == []


def test_graph_and_atlas(tmp_path):
    for p, t in (('specs/box/spec.md', MAIN), ('changes/many/specs/box/spec.md', DELTA), ('changes/many/proposal.md', '# 여러 개 보관\n')):
        f = tmp_path / 'openspec' / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(t, encoding='utf-8')
    G = B.Graph()
    mentions = B.load_openspec(G, 'notes', str(tmp_path))
    assert G.nodes['cap:notes:box']['title'] == '노트 보관함'
    assert G.nodes['req:notes:box#US1']['status'] == 'current'
    assert G.nodes['req:notes:box#FR-002']['status'] == 'proposed'
    assert [n['name'] for n in G.nodes.values() if n['kind'] == 'scenario'][0].startswith('노트가 있다, When')
    assert ('req:notes:box#US1', 'web/box.js') in {(m[0], m[1]) for m in mentions}
    assert atlas.spec_facts(MAIN, 'box') == ('노트 보관함', '다 쓴 노트를 치워 두는 곳이다.', ['노트를 보관한다'])
