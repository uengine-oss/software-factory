# 스펙 델타의 꼴(`openspec/changes/<이름>/specs/<capability>/spec.md`)

Accept 때 수집기가 `openspec archive <이름> --yes` 로 본 스펙(`openspec/specs/<capability>/spec.md`)에 합친다.
review-request.sh 가 검수 요청 전에 같은 archive 를 임시 사본에서 미리 돌려 보므로, 이 꼴이 틀리면 검수 요청이 거절된다.

```markdown
## ADDED Requirements

### Requirement: 다크 모드 토글
앱은 머리 막대에 밝은 · 어두운 화면을 바꾸는 토글을 보여야 한다(SHALL). 고른 값은 다음에 열 때도 유지되어야 한다(SHALL).

#### Scenario: 토글을 누르면 어두운 화면이 된다
- **WHEN** 사용자가 밝은 화면에서 토글을 누르면
- **THEN** 화면이 어두운 테마로 바뀌고 토글이 「켜짐」을 보인다

#### Scenario: 다시 열어도 유지된다
- **WHEN** 어두운 화면으로 바꾼 뒤 페이지를 다시 열면
- **THEN** 어두운 화면으로 열린다
```

- 절: `## ADDED Requirements` · `## MODIFIED Requirements`(본 스펙의 같은 이름 요구사항을 통째로 다시 씀) · `## REMOVED Requirements` · `## RENAMED Requirements`.
- 요구사항마다 본문에 SHALL 또는 MUST 가 한 번 이상, `#### Scenario:` 가 하나 이상(머리는 `####` 네 개).
- capability 이름은 영문 kebab(`theme-toggle`). 처음 생기는 capability 는 ADDED 만 쓴다.
- 확인: `openspec validate <이름>` 과 `bash .claude/tools/change/review-request.sh <change 폴더>`(archive 미리 보기).
