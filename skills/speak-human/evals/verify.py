#!/usr/bin/env python3
"""核对评测证据与不可变字符串；不把格式检查当语义评测。"""
import hashlib
import json
import re
from pathlib import Path

from record_round import validate_case

ROOT = Path(__file__).resolve().parent.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ids = set()
    uncertain = []
    changed = 0
    print('轮次 | 用例数 | 修改技能 | 输出AI味均分 | 输出逻辑均分')
    round_count = len(list((ROOT / 'evals').glob('round-*.json')))
    assert round_count >= 10
    for n in range(1, round_count + 1):
        record = json.loads((ROOT / f'evals/round-{n:02}.json').read_text())
        assert record['round'] == n
        assert record['before_sha256'] == sha(ROOT / f'evals/snapshots/v{n-1:02}.md')
        assert record['after_sha256'] == sha(ROOT / f'evals/snapshots/v{n:02}.md')
        assert record['changed'] == (record['before_sha256'] != record['after_sha256'])
        changed += record['changed']
        cases = record['cases']
        for c in cases:
            assert c['id'] not in ids, c['id']
            ids.add(c['id'])
            validate_case(c)
            uncertain.extend(c['id'] for k in c['checks'] if k['status'] == 'uncertain')
        rewrites = [c for c in cases if c.get('mode', 'rewrite') == 'rewrite']
        averages = [sum(sum(c['output_scores'][dim]) for c in rewrites) / len(rewrites) if rewrites else None for dim in ('ai', 'logic')]
        print(n, len(cases), record['changed'], *averages, sep=' | ')
    assert sha(ROOT / 'SKILL.md') == sha(ROOT / f'evals/snapshots/v{round_count:02}.md')
    for document in (ROOT / 'SKILL.md', ROOT / 'references/rubric.md', ROOT / 'references/research.md'):
        for target in re.findall(r'\]\(([^)]+)\)', document.read_text()):
            if '://' not in target and not target.startswith('#'):
                assert (document.parent / target.split('#')[0]).exists(), target
    print(f'PASS: {round_count}轮，{len(ids)}项开发测试，{changed}轮修改；原意未消歧的用例：{sorted(set(uncertain))}')
    print('以上仅复核记录、哈希、评分范围及指定字符串；语义和文风评分来自记录中的模型评审。')


if __name__ == '__main__':
    main()
