"""Insert the CS routing instructions into an existing software-factory skill."""
import argparse
from pathlib import Path
import tempfile

FRAGMENT = Path(__file__).with_name('software-factory-CS.md')


def install(path, apply=False):
    path = path.resolve(strict=True)
    text = path.read_text(encoding='utf-8')
    parts = text.split('\n---\n', 1)
    if len(parts) != 2 or not text.startswith('---\n') or 'name: software-factory' not in parts[0].splitlines():
        raise ValueError('software-factory 스킬의 YAML 머리말을 확인하세요.')
    markers = ('siteRegistration.eventId', 'maintenance.caseId', 'maintenance.eventId',
               'maintenance-case/SKILL.md', 'inbox-thread')
    if all(x in parts[1] for x in markers):
        return '이미 연결됨'
    if any(x in parts[1] for x in markers):
        raise ValueError('기존 연결이 일부 있습니다. software-factory-CS.md와 직접 대조하세요.')
    if not apply:
        return '연결 예정'
    backup = path.with_name(path.name + '.before-cs')
    with backup.open('xb') as f:
        f.write(path.read_bytes())
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as f:
        f.write(parts[0] + '\n---\n\n' + FRAGMENT.read_text(encoding='utf-8') + '\n' + parts[1])
    Path(f.name).replace(path)
    return '연결 완료'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--skill', type=Path, default=Path.home()/'.codex/skills/software-factory/SKILL.md')
    args = parser.parse_args()
    print(install(args.skill, args.apply))
