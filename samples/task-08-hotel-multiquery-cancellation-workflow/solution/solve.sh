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


MONTHS=['January','February','March','April','May','June','July','August','September','October','November','December']

def expected():
    _, df=read_hotel(); d=df.copy(); d['month_num']=d['arrival_date_month'].map({m:i+1 for i,m in enumerate(MONTHS)}); d['arrival_year_month']=d['arrival_date_year'].astype(str)+'-'+d['month_num'].astype(str).str.zfill(2); d['total_nights']=d['stays_in_week_nights']+d['stays_in_weekend_nights']
    q1=d.groupby(['arrival_year_month','hotel']).agg(bookings=('is_canceled','size'), cancellations=('is_canceled','sum'), avg_adr=('adr','mean')).reset_index(); q1['cancellation_rate']=(q1['cancellations']/q1['bookings']).round(6); q1['avg_adr']=q1['avg_adr'].round(6); q1=q1[['arrival_year_month','hotel','bookings','cancellations','cancellation_rate','avg_adr']].sort_values(['arrival_year_month','hotel']).reset_index(drop=True)
    q2=d.groupby(['country']).agg(bookings=('is_canceled','size'), cancellations=('is_canceled','sum')).reset_index(); q2=q2[q2['bookings']>=100]; q2['cancellation_rate']=(q2['cancellations']/q2['bookings']).round(6); q2=q2.sort_values(['cancellation_rate','bookings','country'], ascending=[False,False,True]).head(20).reset_index(drop=True)
    q3=d.groupby(['hotel','total_nights']).agg(bookings=('is_canceled','size'), cancellations=('is_canceled','sum'), avg_adr=('adr','mean')).reset_index(); q3=q3[q3['bookings']>=100]; q3['cancellation_rate']=(q3['cancellations']/q3['bookings']).round(6); q3['avg_adr']=q3['avg_adr'].round(6); q3=q3.sort_values(['hotel','total_nights']).reset_index(drop=True)
    q4=d.groupby(['total_of_special_requests']).agg(bookings=('is_canceled','size'), cancellations=('is_canceled','sum')).reset_index(); q4['cancellation_rate']=(q4['cancellations']/q4['bookings']).round(6); q4=q4.sort_values('total_of_special_requests').reset_index(drop=True)
    max_month=q1.sort_values(['cancellation_rate','bookings'], ascending=[False,False]).iloc[0]
    max_country=q2.iloc[0]
    final={'dataset':'hotel-booking-demand','highest_month_hotel_cancellation':{'arrival_year_month':max_month['arrival_year_month'],'hotel':max_month['hotel'],'cancellation_rate':float(max_month['cancellation_rate'])},'highest_risk_country_min100':{'country':str(max_country['country']),'cancellation_rate':float(max_country['cancellation_rate']),'bookings':int(max_country['bookings'])},'special_request_levels_evaluated':int(len(q4))}
    return q1,q2,q3,q4,final

def solve():
    q1,q2,q3,q4,final=expected(); q1.to_csv(WORK/'q1_monthly_hotel_kpis.csv',index=False); q2.to_csv(WORK/'q2_country_risk_top20.csv',index=False); q3.to_csv(WORK/'q3_stay_length_risk.csv',index=False); q4.to_csv(WORK/'q4_special_requests_effect.csv',index=False); write_json(WORK/'final_cancellation_recommendation.json',final)

def test_outputs():
    q1,q2,q3,q4,final=expected(); compare_csv(WORK/'q1_monthly_hotel_kpis.csv',q1,key_cols=['arrival_year_month','hotel']); compare_csv(WORK/'q2_country_risk_top20.csv',q2,key_cols=['country']); compare_csv(WORK/'q3_stay_length_risk.csv',q3,key_cols=['hotel','total_nights']); compare_csv(WORK/'q4_special_requests_effect.csv',q4,key_cols=['total_of_special_requests']); compare_json(WORK/'final_cancellation_recommendation.json',final)
if __name__ == '__main__':
    if '--solve' in os.sys.argv: solve()

PYTHON_SOLUTION
