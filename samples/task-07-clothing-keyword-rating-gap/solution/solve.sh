#!/bin/bash
set -euo pipefail
# Self-contained oracle solution. Do not depend on /tests being mounted during the oracle stage.
python3 - --solve <<'PYTHON_SOLUTION'

import argparse, json, math, os, re, hashlib
from pathlib import Path
import pandas as pd
import numpy as np

WORK = Path('/workspace')
DATA = WORK / 'data'


def _norm(s):
    return re.sub(r'[^a-z0-9]+', '', str(s).lower())


def find_csv(required_cols=None, name_hint=None):
    candidates = list(DATA.rglob('*.csv'))
    if not candidates:
        raise AssertionError(f'No CSV files found under {DATA}')
    if name_hint:
        hinted = [p for p in candidates if name_hint.lower() in p.name.lower()]
        candidates = hinted + [p for p in candidates if p not in hinted]
    if required_cols:
        req = {_norm(c) for c in required_cols}
        for p in candidates:
            try:
                cols = pd.read_csv(p, nrows=5).columns
            except Exception:
                continue
            if req.issubset({_norm(c) for c in cols}):
                return p
        raise AssertionError(f'No CSV with required cols {required_cols}; saw {[str(p) for p in candidates[:10]]}')
    return candidates[0]


def read_hotel():
    p = find_csv(['hotel','is_canceled','lead_time','arrival_date_year','arrival_date_month','adr'], 'hotel')
    df = pd.read_csv(p)
    return p, df


def read_clothing():
    p = find_csv(['Review Text','Rating','Recommended IND','Class Name'], 'clothing')
    df = pd.read_csv(p)
    return p, df


def image_files():
    exts = {'.png','.jpg','.jpeg','.bmp','.gif','.webp'}
    files = sorted([p for p in DATA.rglob('*') if p.is_file() and p.suffix.lower() in exts], key=lambda p: str(p.relative_to(DATA)).lower())
    if not files:
        raise AssertionError(f'No image files found under {DATA}')
    return files


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, sort_keys=True), encoding='utf-8')


def rounded(x, nd=6):
    if pd.isna(x): return None
    return round(float(x), nd)


def assert_close(a, b, tol=1e-6, msg=''):
    if pd.isna(a) and pd.isna(b): return
    assert abs(float(a)-float(b)) <= tol, f'{msg} expected {b}, got {a}'


def compare_csv(actual_path, expected_df, key_cols=None, float_tol=1e-6):
    actual_path = Path(actual_path)
    assert actual_path.exists(), f'Missing required file: {actual_path}'
    actual = pd.read_csv(actual_path)
    assert list(actual.columns) == list(expected_df.columns), f'Columns mismatch in {actual_path.name}: expected {list(expected_df.columns)}, got {list(actual.columns)}'
    assert len(actual) == len(expected_df), f'Row count mismatch in {actual_path.name}: expected {len(expected_df)}, got {len(actual)}'
    if key_cols:
        actual = actual.sort_values(key_cols).reset_index(drop=True)
        expected_df = expected_df.sort_values(key_cols).reset_index(drop=True)
    else:
        actual = actual.reset_index(drop=True)
        expected_df = expected_df.reset_index(drop=True)
    for col in expected_df.columns:
        if pd.api.types.is_numeric_dtype(expected_df[col]):
            for i,(a,b) in enumerate(zip(actual[col], expected_df[col])):
                assert_close(a,b,float_tol, f'{actual_path.name} col={col} row={i}')
        else:
            av = actual[col].astype(str).fillna('').tolist()
            ev = expected_df[col].astype(str).fillna('').tolist()
            assert av == ev, f'{actual_path.name} col={col} values mismatch'


def compare_json(actual_path, expected, tol=1e-6):
    actual_path = Path(actual_path)
    assert actual_path.exists(), f'Missing required file: {actual_path}'
    actual = json.loads(actual_path.read_text(encoding='utf-8'))
    def rec(a,e,path=''):
        assert type(a) == type(e), f'{actual_path.name}{path}: type mismatch expected {type(e).__name__}, got {type(a).__name__}'
        if isinstance(e, dict):
            assert set(a.keys()) == set(e.keys()), f'{actual_path.name}{path}: keys mismatch expected {set(e)}, got {set(a)}'
            for k in e: rec(a[k], e[k], path+'.'+str(k))
        elif isinstance(e, list):
            assert len(a) == len(e), f'{actual_path.name}{path}: list length mismatch'
            for i,(aa,ee) in enumerate(zip(a,e)): rec(aa,ee,path+f'[{i}]')
        elif isinstance(e, float):
            assert_close(a,e,tol,f'{actual_path.name}{path}')
        else:
            assert a == e, f'{actual_path.name}{path}: expected {e}, got {a}'
    rec(actual, expected)


KEYWORDS=['return','returned','small','large','poor','cheap','disappointed','uncomfortable','scratchy']

def expected():
    _, df = read_clothing()
    d=df.copy(); text=d['Review Text'].fillna('').astype(str).str.lower()
    pattern='|'.join(KEYWORDS)
    d['has_complaint_keyword']=text.str.contains(pattern, regex=True)
    d['review_length_words']=text.str.split().apply(len)
    out=d.groupby(['Department Name','Class Name'], dropna=False).agg(n_reviews=('Rating','size'), avg_rating=('Rating','mean'), recommendation_rate=('Recommended IND','mean'), complaint_keyword_rate=('has_complaint_keyword','mean'), median_review_length=('review_length_words','median')).reset_index()
    out=out[out['n_reviews']>=30].copy()
    for c in ['avg_rating','recommendation_rate','complaint_keyword_rate','median_review_length']:
        out[c]=out[c].round(6)
    out=out.sort_values(['complaint_keyword_rate','n_reviews','Department Name','Class Name'], ascending=[False,False,True,True]).reset_index(drop=True)
    summary={'dataset':'womens-ecommerce-clothing-reviews','keywords':KEYWORDS,'groups_evaluated':int(len(out)),'highest_complaint_group':out.iloc[0].to_dict() if len(out) else {}}
    # normalize numeric types for json
    if summary['highest_complaint_group']:
        summary['highest_complaint_group']={k:(int(v) if isinstance(v,np.integer) else float(v) if isinstance(v,np.floating) else v) for k,v in summary['highest_complaint_group'].items()}
    return out, summary

def solve():
    out,s=expected(); out.to_csv(WORK/'keyword_rating_gap.csv', index=False); write_json(WORK/'keyword_rating_gap_summary.json', s)

def test_outputs():
    out,s=expected(); compare_csv(WORK/'keyword_rating_gap.csv', out, key_cols=['Department Name','Class Name']); compare_json(WORK/'keyword_rating_gap_summary.json', s)
if __name__ == '__main__':
    if '--solve' in os.sys.argv: solve()

PYTHON_SOLUTION
