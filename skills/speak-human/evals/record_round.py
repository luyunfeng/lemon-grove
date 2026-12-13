#!/usr/bin/env python3
"""保存人工/模型评审记录与当轮技能快照；不自动判断语义或 AI 来源。"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def validate_case(case):
    for key in ('id', 'input', 'output', 'checks', 'input_scores', 'output_scores', 'reason'):
        if not case.get(key):
            raise ValueError(f'{case.get("id")}: missing {key}')
    for field in ('input_scores', 'output_scores'):
        for dimension in ('ai', 'logic'):
            values = case[field][dimension]
            if len(values) != 5 or any(type(v) is not int or v not in (0, 1, 2) for v in values):
                raise ValueError(f'{case["id"]}: invalid score {field}.{dimension}')
    for check in case['checks']:
        if not check.get('claim') or not check.get('evidence') or check['status'] not in ('pass', 'fail', 'uncertain'):
            raise ValueError(f'{case["id"]}: invalid semantic review')
    for literal in case.get('locks', []):
        if literal not in case['input'] or literal not in case['output']:
            raise ValueError(f'{case["id"]}: exact lock missing: {literal!r}')


def main():
    record = json.load(sys.stdin)
    n = record['round']
    if type(n) is not int or not 1 <= n <= 20:
        raise ValueError('round must be 1..20')
    for key in ('focus', 'review_method', 'finding', 'decision'):
        if not record.get(key):
            raise ValueError(f'missing {key}')
    if not record.get('cases'):
        raise ValueError('empty cases')
    for case in record['cases']:
        validate_case(case)
    before = ROOT / f'evals/snapshots/v{n-1:02}.md'
    if not before.exists():
        raise ValueError('missing previous snapshot')
    result = ROOT / f'evals/round-{n:02}.json'
    snapshot = ROOT / f'evals/snapshots/v{n:02}.md'
    if result.exists() or snapshot.exists():
        raise ValueError('round already recorded; do not overwrite evidence')
    text = (ROOT / 'SKILL.md').read_bytes()
    record['before_sha256'] = hashlib.sha256(before.read_bytes()).hexdigest()
    record['after_sha256'] = hashlib.sha256(text).hexdigest()
    record['changed'] = record['before_sha256'] != record['after_sha256']
    record['score_order'] = {'ai': ['空泛', '冗余', '机械', '别扭', '失配'], 'logic': ['重点', '分组', '关系', '展开', '可扫读']}
    record.setdefault('generation_method', '主线程模型根据当轮技能生成并自评；非独立调用、非盲评')
    snapshot.write_bytes(text)
    result.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'round': n, 'cases': len(record['cases']), 'changed': record['changed']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
