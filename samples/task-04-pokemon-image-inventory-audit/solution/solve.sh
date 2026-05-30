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


from PIL import Image

def manifest():
    rows=[]
    for p in image_files():
        with Image.open(p) as im:
            arr = np.asarray(im.convert('RGB'), dtype=np.float32)
            rel = str(p.relative_to(DATA)).replace('\\','/')
            rows.append({
                'relative_path': rel,
                'width': int(im.width),
                'height': int(im.height),
                'mode': im.mode,
                'has_alpha': bool(im.mode in ('RGBA','LA') or ('transparency' in im.info)),
                'file_size_bytes': int(p.stat().st_size),
                'sha256_prefix': hashlib.sha256(p.read_bytes()).hexdigest()[:16],
                'brightness_mean': round(float(arr.mean()), 6)
            })
    return pd.DataFrame(rows).sort_values('relative_path').reset_index(drop=True)

def expected():
    m = manifest()
    mode_counts = {str(k): int(v) for k,v in m['mode'].value_counts().sort_index().items()}
    summary = {
        'dataset': 'pokemon-images-dataset',
        'image_count': int(len(m)),
        'mode_counts': mode_counts,
        'alpha_image_count': int(m['has_alpha'].sum()),
        'min_width': int(m['width'].min()), 'max_width': int(m['width'].max()),
        'min_height': int(m['height'].min()), 'max_height': int(m['height'].max()),
        'median_brightness': rounded(m['brightness_mean'].median())
    }
    return m, summary

def solve():
    m,s=expected(); m.to_csv(WORK/'image_inventory.csv', index=False); write_json(WORK/'image_summary.json', s)

def test_outputs():
    m,s=expected(); compare_csv(WORK/'image_inventory.csv', m, key_cols=['relative_path']); compare_json(WORK/'image_summary.json', s)
if __name__ == '__main__':
    if '--solve' in os.sys.argv: solve()

PYTHON_SOLUTION
