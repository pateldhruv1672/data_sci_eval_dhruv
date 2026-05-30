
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



def assert_close(a, b, tol=1e-4, msg=''):
    if pd.isna(a) and pd.isna(b):
        return True
    try:
        return abs(float(a)-float(b)) <= tol
    except Exception:
        return False

# The verifier is intentionally data-science centric rather than brittle about
# cosmetic schema choices. It accepts harmless aliases such as avg_rating vs
# average_rating, snake_case vs title case, and data/images/x.png vs images/x.png.
# It still fails when required artifacts are missing, row sets are wrong, or the
# computed values/aggregations are materially incorrect.
FAILURES = []
COMPONENTS = {
    'artifacts_present': [],
    'schema_coverage': [],
    'row_set_correctness': [],
    'numeric_correctness': [],
    'categorical_correctness': [],
    'semantic_correctness': []
}

ALIAS_GROUPS = [
    ['dataset','dataset_name','source_dataset','data_source'],
    ['segments_evaluated','number_of_segments_evaluated','n_segments','segment_count','segments_count'],
    ['total_bookings','bookings_total','n_bookings','booking_count','row_count','rows'],
    ['total_cancellations','cancellations_total','n_cancellations','cancelled_bookings'],
    ['overall_cancellation_rate','cancellation_rate_overall','overall_cancel_rate'],
    ['top_risk_segment','highest_risk_segment','top_segment','worst_segment'],
    ['lead_time_band','leadtime_band','lead_time_bucket','leadtime_bucket','band'],
    ['highest_cancellation_band','highest_cancel_band','top_cancellation_band','worst_band'],
    ['gross_room_value','gross_revenue','room_value','estimated_room_value'],
    ['avg_total_nights','average_total_nights','mean_total_nights','total_nights_avg'],
    ['avg_adr','average_adr','mean_adr'],
    ['avg_rating','average_rating','mean_rating'],
    ['recommendation_rate','recommended_rate','recommend_rate'],
    ['negative_signal_rate','negative_rate','complaint_rate'],
    ['complaint_keyword_rate','keyword_rate','complaint_rate'],
    ['median_review_length','median_text_length','median_review_chars','median_length'],
    ['department name','department_name','department'],
    ['division name','division_name','division'],
    ['class name','class_name','class'],
    ['source_row_id','row_id','source_index','index'],
    ['arrival_year_month','year_month','arrival_month','month'],
    ['total_of_special_requests','special_requests','num_special_requests'],
    ['relative_path','path','file_path','image_path','filename'],
    ['sha256_prefix','sha256','hash_prefix','sha_prefix'],
    ['file_size_bytes','size_bytes','file_size'],
    ['brightness_mean','mean_brightness','avg_brightness'],
    ['brightness_std','std_brightness','brightness_standard_deviation'],
    ['aspect_ratio','ratio'],
    ['outlier_type','type','category'],
    ['file_type','extension','ext'],
    ['total_size_bytes','size_bytes_total','total_bytes'],
    ['file_count','count','n_files'],
]

ALIAS = {}
for group in ALIAS_GROUPS:
    canon = _norm(group[0])
    for item in group:
        ALIAS[_norm(item)] = canon

def _canon_name(s):
    n = _norm(s)
    return ALIAS.get(n, n)

def _path_norm(s):
    s = str(s).replace('\\\\','/').replace('\\','/').strip()
    s = re.sub(r'^(?:/workspace/)?(?:data/)?', '', s)
    s = re.sub(r'^\./', '', s)
    return s.lower()

def _text_norm(s):
    if pd.isna(s):
        return ''
    st = str(s).strip()
    # Treat paths specially.
    if '/' in st or '\\' in st or re.search(r'\.(png|jpg|jpeg|gif|bmp|webp)$', st, re.I):
        return _path_norm(st)
    return re.sub(r'\s+', ' ', st).strip().lower()

def _score(name, value):
    COMPONENTS.setdefault(name, []).append(float(value))

def _fail(msg):
    FAILURES.append(msg)

def _flatten_json(obj, prefix=''):
    out=[]
    if isinstance(obj, dict):
        for k,v in obj.items():
            out.extend(_flatten_json(v, f'{prefix}.{k}' if prefix else str(k)))
    elif isinstance(obj, list):
        for i,v in enumerate(obj):
            out.extend(_flatten_json(v, f'{prefix}[{i}]'))
    else:
        out.append((prefix, obj))
    return out

def _build_colmap(actual_cols, expected_cols):
    actual_by_canon = {}
    for c in actual_cols:
        actual_by_canon.setdefault(_canon_name(c), []).append(c)
    mapping = {}
    for ec in expected_cols:
        cn = _canon_name(ec)
        if cn in actual_by_canon:
            mapping[ec] = actual_by_canon[cn][0]
            continue
        # conservative substring fallback for obvious aliases
        candidates = [a for a in actual_cols if cn and (cn in _canon_name(a) or _canon_name(a) in cn)]
        if len(candidates) == 1:
            mapping[ec] = candidates[0]
    return mapping

def _canonicalize_df(actual, expected_cols):
    mapping = _build_colmap(actual.columns, expected_cols)
    out = pd.DataFrame()
    for ec in expected_cols:
        if ec in mapping:
            out[ec] = actual[mapping[ec]]
    return out, mapping

def write_component_scores():
    out = {}
    for k, vals in COMPONENTS.items():
        out[k] = round(float(np.mean(vals)), 6) if vals else 0.0
    # Production pass should be driven mostly by values/row sets; schema is reported
    # but not allowed to dominate the reward when aliases preserve the meaning.
    out['overall'] = round(
        0.20*out.get('artifacts_present',0) +
        0.15*out.get('schema_coverage',0) +
        0.20*out.get('row_set_correctness',0) +
        0.30*out.get('numeric_correctness',0) +
        0.10*out.get('categorical_correctness',0) +
        0.05*out.get('semantic_correctness',0), 6)
    out['failures'] = FAILURES[:20]
    logdir = Path('/logs/verifier')
    try:
        logdir.mkdir(parents=True, exist_ok=True)
        (logdir/'component_scores.json').write_text(json.dumps(out, indent=2, sort_keys=True), encoding='utf-8')
    except Exception:
        pass
    return out

def compare_csv(actual_path, expected_df, key_cols=None, float_tol=1e-4):
    actual_path = Path(actual_path)
    if not actual_path.exists():
        _score('artifacts_present', 0); _fail(f'Missing required CSV artifact: {actual_path.name}'); write_component_scores(); assert False, FAILURES[-1]
    _score('artifacts_present', 1)
    actual_raw = pd.read_csv(actual_path)
    expected_df = expected_df.copy()
    actual, mapping = _canonicalize_df(actual_raw, list(expected_df.columns))
    _score('schema_coverage', len(mapping)/max(1, len(expected_df.columns)))
    missing = [c for c in expected_df.columns if c not in mapping]
    if missing:
        _fail(f'{actual_path.name}: missing semantically required columns {missing}; present columns={list(actual_raw.columns)}')
    if len(actual_raw) != len(expected_df):
        _score('row_set_correctness', 0); _fail(f'{actual_path.name}: row count expected {len(expected_df)}, got {len(actual_raw)}')
    else:
        _score('row_set_correctness', 1)

    # Only compare columns that were mapped; missing required columns are already failures.
    common = [c for c in expected_df.columns if c in actual.columns]
    actual = actual[common].copy(); expected_common = expected_df[common].copy()
    if key_cols:
        mapped_key_cols = [k for k in key_cols if k in common]
        if len(mapped_key_cols) == len(key_cols):
            actual = actual.sort_values(mapped_key_cols).reset_index(drop=True)
            expected_common = expected_common.sort_values(mapped_key_cols).reset_index(drop=True)
        else:
            _fail(f'{actual_path.name}: missing key columns for row alignment: {[k for k in key_cols if k not in common]}')
            actual = actual.reset_index(drop=True); expected_common = expected_common.reset_index(drop=True)
    else:
        actual = actual.reset_index(drop=True); expected_common = expected_common.reset_index(drop=True)
    n = min(len(actual), len(expected_common))
    num_total = num_ok = cat_total = cat_ok = 0
    for col in common:
        exp_col = expected_common[col].iloc[:n]
        act_col = actual[col].iloc[:n]
        if pd.api.types.is_numeric_dtype(exp_col):
            for a,b in zip(act_col, exp_col):
                num_total += 1
                if assert_close(a,b,float_tol): num_ok += 1
        else:
            for a,b in zip(act_col, exp_col):
                cat_total += 1
                if _text_norm(a) == _text_norm(b): cat_ok += 1
    num_score = num_ok / num_total if num_total else 1.0
    cat_score = cat_ok / cat_total if cat_total else 1.0
    _score('numeric_correctness', num_score)
    _score('categorical_correctness', cat_score)
    _score('semantic_correctness', min(num_score, cat_score))
    if missing or len(actual_raw) != len(expected_df) or num_score < 0.98 or cat_score < 0.95:
        if num_score < 0.98: _fail(f'{actual_path.name}: numeric correctness {num_score:.3f} below threshold')
        if cat_score < 0.95: _fail(f'{actual_path.name}: categorical/path correctness {cat_score:.3f} below threshold')
        write_component_scores()
        assert False, '; '.join(FAILURES[-5:])
    write_component_scores()

def compare_json(actual_path, expected, tol=1e-4):
    actual_path = Path(actual_path)
    if not actual_path.exists():
        _score('artifacts_present', 0); _fail(f'Missing required JSON artifact: {actual_path.name}'); write_component_scores(); assert False, FAILURES[-1]
    _score('artifacts_present', 1)
    try:
        actual = json.loads(actual_path.read_text(encoding='utf-8'))
    except Exception as e:
        _score('schema_coverage', 0); _fail(f'{actual_path.name}: invalid JSON: {e}'); write_component_scores(); assert False, FAILURES[-1]
    exp_leaves = _flatten_json(expected)
    act_leaves = _flatten_json(actual)
    # Ignore pure provenance fields as optional metadata; they are useful but not DS correctness.
    optional_keys = {'dataset','source_dataset','data_source'}
    exp_leaves = [(p,v) for p,v in exp_leaves if _canon_name(p.split('.')[-1]) not in optional_keys]
    act_by_key = {}
    for p,v in act_leaves:
        last = re.sub(r'\[\d+\]','',p.split('.')[-1])
        act_by_key.setdefault(_canon_name(last), []).append((p,v))
        act_by_key.setdefault(_canon_name(p), []).append((p,v))
    matched = num_total = num_ok = cat_total = cat_ok = 0
    for ep, ev in exp_leaves:
        last = re.sub(r'\[\d+\]','',ep.split('.')[-1])
        keys = [_canon_name(last), _canon_name(ep)]
        candidates = []
        for k in keys:
            candidates.extend(act_by_key.get(k, []))
        # fallback: compare any leaf with same canonical suffix
        if not candidates:
            epcanon = _canon_name(ep)
            candidates = [(p,v) for p,v in act_leaves if _canon_name(p).endswith(epcanon) or epcanon.endswith(_canon_name(p))]
        ok = False
        if isinstance(ev, (int,float,np.integer,np.floating)) and not isinstance(ev, bool):
            num_total += 1
            for _, av in candidates:
                if assert_close(av, ev, tol): ok = True; break
            if ok: num_ok += 1
        else:
            cat_total += 1
            for _, av in candidates:
                if _text_norm(av) == _text_norm(ev): ok = True; break
            if ok: cat_ok += 1
        if ok: matched += 1
        else: _fail(f'{actual_path.name}: did not find expected value for {ep}={ev}')
    coverage = matched / max(1, len(exp_leaves))
    num_score = num_ok / num_total if num_total else 1.0
    cat_score = cat_ok / cat_total if cat_total else 1.0
    _score('schema_coverage', coverage)
    _score('row_set_correctness', coverage)
    _score('numeric_correctness', num_score)
    _score('categorical_correctness', cat_score)
    _score('semantic_correctness', coverage)
    # JSON summaries are secondary artifacts. Require most fields and numeric values, but do
    # not fail solely because the model nested fields differently or added extra keys.
    if coverage < 0.80 or num_score < 0.90:
        write_component_scores()
        assert False, '; '.join(FAILURES[-5:])
    write_component_scores()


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
