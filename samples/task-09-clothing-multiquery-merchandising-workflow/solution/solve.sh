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


NEG=['return','returned','small','large','poor','cheap','disappointed','uncomfortable','scratchy','bad','thin']

def expected():
    _,df=read_clothing(); d=df.copy(); text=d['Review Text'].fillna('').astype(str).str.lower(); d['review_length_words']=text.str.split().apply(len); d['has_negative_signal']=text.str.contains('|'.join(NEG),regex=True)
    q1=d.groupby(['Department Name']).agg(n_reviews=('Rating','size'),avg_rating=('Rating','mean'),recommendation_rate=('Recommended IND','mean'),negative_signal_rate=('has_negative_signal','mean')).reset_index();
    for c in ['avg_rating','recommendation_rate','negative_signal_rate']: q1[c]=q1[c].round(6)
    q1=q1.sort_values(['recommendation_rate','n_reviews'],ascending=[True,False]).reset_index(drop=True)
    q2=d.groupby(['Department Name','Class Name']).agg(n_reviews=('Rating','size'),avg_rating=('Rating','mean'),recommendation_rate=('Recommended IND','mean'),negative_signal_rate=('has_negative_signal','mean'),median_review_length=('review_length_words','median')).reset_index(); q2=q2[q2['n_reviews']>=40].copy()
    for c in ['avg_rating','recommendation_rate','negative_signal_rate','median_review_length']: q2[c]=q2[c].round(6)
    q2=q2.sort_values(['recommendation_rate','negative_signal_rate','n_reviews'], ascending=[True,False,False]).head(15).reset_index(drop=True)
    # top complaint keywords per department
    rows=[]
    for dept, sub in d.groupby('Department Name', dropna=False):
        txt=' '.join(sub['Review Text'].fillna('').astype(str).str.lower().tolist())
        for kw in NEG:
            rows.append({'Department Name':dept,'keyword':kw,'count':int(txt.count(kw))})
    q3=pd.DataFrame(rows).sort_values(['Department Name','count','keyword'],ascending=[True,False,True]).groupby('Department Name').head(3).reset_index(drop=True)
    worst=q2.iloc[0]
    final={'dataset':'womens-ecommerce-clothing-reviews','worst_class_min40':{'Department Name':worst['Department Name'],'Class Name':worst['Class Name'],'recommendation_rate':float(worst['recommendation_rate']),'negative_signal_rate':float(worst['negative_signal_rate']),'n_reviews':int(worst['n_reviews'])},'negative_keywords':NEG}
    return q1,q2,q3,final

def solve():
    q1,q2,q3,final=expected(); q1.to_csv(WORK/'q1_department_health.csv',index=False); q2.to_csv(WORK/'q2_low_recommendation_classes.csv',index=False); q3.to_csv(WORK/'q3_department_complaint_keywords.csv',index=False); write_json(WORK/'final_merchandising_audit.json',final)

def test_outputs():
    q1,q2,q3,final=expected(); compare_csv(WORK/'q1_department_health.csv',q1,key_cols=['Department Name']); compare_csv(WORK/'q2_low_recommendation_classes.csv',q2,key_cols=['Department Name','Class Name']); compare_csv(WORK/'q3_department_complaint_keywords.csv',q3,key_cols=['Department Name','keyword']); compare_json(WORK/'final_merchandising_audit.json',final)
if __name__ == '__main__':
    if '--solve' in os.sys.argv: solve()

PYTHON_SOLUTION
