import pytest
from install import install


def test_install_twice(tmp_path):
    path = tmp_path / 'SKILL.md'
    initial = '---\nname: software-factory\n---\n원문\n'
    path.write_text(initial)
    assert install(path) == '연결 예정'
    assert path.read_text() == initial
    assert install(path, True) == '연결 완료'
    assert install(path, True) == '이미 연결됨'
    assert path.read_text().endswith('원문\n')
    assert path.with_name('SKILL.md.before-cs').read_text() == initial


@pytest.mark.parametrize('text', ['---\nname: other\n---\n', '---\nname: software-factory\n---\nmaintenance.caseId'])
def test_preserve_partial_or_unknown_skill(tmp_path, text):
    path = tmp_path / 'SKILL.md'
    path.write_text(text)
    with pytest.raises(ValueError):
        install(path, True)
    assert path.read_text() == text
