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



def band(x):
    if x <= 7: return '00-07'
    if x <= 30: return '08-30'
    if x <= 90: return '31-90'
    if x <= 180: return '91-180'
    return '181-plus'

def expected():
    _, df = read_hotel()
    d = df.copy()
    d['lead_time_band'] = d['lead_time'].apply(band)
    d['total_nights'] = d['stays_in_week_nights'] + d['stays_in_weekend_nights']
    d['gross_room_value'] = d['adr'] * d['total_nights']
    out = d.groupby(['hotel','lead_time_band']).agg(
        bookings=('is_canceled','size'),
        cancellations=('is_canceled','sum'),
        avg_total_nights=('total_nights','mean'),
        avg_adr=('adr','mean'),
        gross_room_value=('gross_room_value','sum')
    ).reset_index()
    out['cancellation_rate'] = out['cancellations']/out['bookings']
    for c in ['avg_total_nights','avg_adr','gross_room_value','cancellation_rate']:
        out[c]=out[c].round(6)
    out = out[['hotel','lead_time_band','bookings','cancellations','cancellation_rate','avg_total_nights','avg_adr','gross_room_value']]
    order = ['00-07','08-30','31-90','91-180','181-plus']
    out['band_order'] = out['lead_time_band'].map({v:i for i,v in enumerate(order)})
    out = out.sort_values(['hotel','band_order']).drop(columns=['band_order']).reset_index(drop=True)
    risk = out.sort_values(['cancellation_rate','gross_room_value'], ascending=[False,False]).iloc[0]
    summary = {
        'dataset': 'hotel-booking-demand',
        'lead_time_bands': order,
        'highest_cancellation_band': {'hotel': risk['hotel'], 'lead_time_band': risk['lead_time_band'], 'cancellation_rate': float(risk['cancellation_rate'])},
        'total_gross_room_value': rounded(d['gross_room_value'].sum())
    }
    return out, summary

def solve():
    out, summary = expected(); out.to_csv(WORK/'lead_time_risk.csv', index=False); write_json(WORK/'lead_time_summary.json', summary)

def test_outputs():
    out, summary = expected(); compare_csv(WORK/'lead_time_risk.csv', out, key_cols=['hotel','lead_time_band']); compare_json(WORK/'lead_time_summary.json', summary)
if __name__ == '__main__':
    if '--solve' in os.sys.argv: solve()

PYTHON_SOLUTION
