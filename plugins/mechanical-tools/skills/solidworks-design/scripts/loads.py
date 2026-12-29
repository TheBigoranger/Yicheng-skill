"""Check all required load cases and reproduce reported values from raw CSV files."""
import csv
import json
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
import hashlib


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


RULES = dict(deflection=('mm','max'), stress=('MPa','max'), pullout=('N','min'),
             pinch=('N','max'), travel=('mm','max'), engagement=('mm','min'))


def need(ok, message):
    if not ok:
        raise ValueError(message)


def document(blob,exact=True):
    def unique(pairs):
        result={}
        for key,value in pairs:
            need(key not in result,'duplicate JSON key: '+key)
            result[key]=value
        return result
    return json.loads(blob,object_pairs_hook=unique,parse_float=Decimal if exact else float)


def scalar(text):
    try:
        x = Decimal(str(text))
    except InvalidOperation:
        raise ValueError('expected decimal measurement') from None
    need(x.is_finite() and -60 <= x.as_tuple().exponent <= 60 and len(x.as_tuple().digits)<=40,
         'nonfinite measurement or unsupported precision')
    return x


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader = csv.DictReader(f)
        need(reader.fieldnames and len(set(reader.fieldnames))==len(reader.fieldnames), 'missing or duplicate columns')
        for row in reader:
            need(None not in row and None not in row.values(), 'incomplete CSV row')
            yield row


def raw_value(row, table, files, identity):
    source = Path(row['source'])
    need(row['source'].strip() and not source.drive.startswith('\\\\'), 'need local evidence file')
    source = (table.parent/source).resolve(strict=True)
    need(source.suffix.lower()=='.csv' and not source.samefile(table), 'need raw CSV distinct from summary')
    sha = digest(source)
    need(sha == row['source_sha256'] == files.setdefault(str(source),sha), 'changed source data')
    column = row['column']
    values,peaks = [],[]
    clock = travel = None
    released = False
    peak = row['metric']=='pullout' and row['reduce']=='peak'
    if row['metric']=='pullout':
        allowed=('force_N','pullout_N') if peak else ('capacity','capacity_N','pullout_N','pullout')
        need(column in allowed,'pullout: require a force channel in N')
    elif row['metric'] in RULES and row['metric']!='pinch':
        metric=row['metric']
        need(column in (metric,metric+'_'+RULES[metric][0]),metric+': wrong physical channel')
    for sample in rows(source):
        need(all(sample.get(k)==row[k] for k in ('case','revision','cad_sha256')),
             'raw case, revision or CAD fingerprint mismatch')
        pair=(sample.get('instance',''),sample.get('configuration',''))
        need(pair==identity.setdefault('part',pair),'mixed clip instances or configurations')
        value = scalar(sample[column])
        if peak:
            step=scalar(sample['travel_mm'])
            flag=sample.get('released')
            need(flag in ('0','1') and (travel is not None or flag=='0'),'mark first release after a locked sample')
            if released:
                if flag=='1':
                    continue
                travel=None
            need(travel is None or step>travel,'provide increasing pullout travel within each cycle')
            travel=step
            released=flag=='1'
            need(value>=0,'negative pullout force magnitude')
            values.append(value)
            if released:
                peaks.append(max(values))
                values=[]
            continue
        if row['metric']=='pullout':
            need('released' not in sample and 'travel_mm' not in sample and 'force_N' not in sample,
                 'use peak on the original force ramp; capacity requires independent measurements')
        if row['metric']=='pinch':
            need(value>=0, 'export nonnegative pinch force magnitudes')
            need({'left_N','right_N'} <= sample.keys(), 'export both synchronous arms as left_N and right_N')
            need({'left_ms','right_ms'}<=sample.keys(),'provide both original pinch clocks in ms')
            tick=scalar(sample['left_ms'])
            need(tick==scalar(sample['right_ms']) and (clock is None or tick>clock),
                 'pinch clocks differ or repeat; align both traces before summing')
            clock=tick
            left,right=scalar(sample['left_N']),scalar(sample['right_N'])
            need(left>=0 and right>=0 and value==left+right,
                 'pinch_total_N must equal simultaneous left_N plus right_N at full precision')
        elif row['metric'] in RULES:
            need(value>=0,'export finite nonnegative magnitudes for the entire phase')
        values.append(value)
    op = row['reduce']
    if peak:
        need(released and peaks,'pullout ramp did not reach release in every cycle')
        identity['cycles']=len(peaks)
        return min(peaks)
    need(values, 'empty source')
    if row['metric'] in RULES:
        need(op == row['bound'], f"{row['metric']}: use {row['bound']} over the full applicable phase")
    if op in ('min','max'):
        return (min if op=='min' else max)(values)
    need(op.startswith('row:') and 1 <= int(op[4:]) <= len(values), 'select min, max or row:N')
    return values[int(op[4:])-1]


def clip(table, requirements, revision, cad_sha, files):
    with localcontext(prec=256):
        return check_cases(table,requirements,revision,cad_sha,files)


def check_cases(table,requirements,revision,cad_sha,files):
    required, worst, seen, results = {}, set(), set(), []
    identity={}
    need(not table.samefile(requirements), 'need independent requirements')
    for rule in rows(requirements):
        case, name = rule['case'],rule['metric']
        key = (case,name)
        need(rule['revision']==revision and case.strip() and name.strip(), 'invalid case or revision')
        need(key not in required and rule['scope'] in ('worst','nominal','other'), 'duplicate or invalid case')
        required[key] = rule
        if rule['scope']=='worst':
            worst.add(name)
    need(RULES.keys() <= worst, 'missing worst-case requirements for '+', '.join(sorted(RULES.keys()-worst)))
    for row in rows(table):
        name = row['metric']
        key = (row['case'],name)
        need(row['revision']==revision and row['cad_sha256']==cad_sha, 'stale CAD or revision')
        need(key in required and key not in seen, 'undeclared or duplicate measurement')
        seen.add(key)
        rule = required[key]
        need(row['bound'] in ('max','min') and row['unit'].strip(), 'invalid bound or unit')
        if name in RULES:
            need((row['unit'],row['bound'])==RULES[name], f'{name}: check units and bound')
        value, limit = scalar(row['actual']), scalar(row['limit'])
        need(all(row[k]==rule[k] for k in ('unit','bound')) and limit==scalar(rule['limit']), 'criteria changed')
        if name in RULES:
            need(value>=0 and limit>0, f'{name}: use magnitudes and positive limits')
        need(all(rule.get(k) and rule[k]==row[k] for k in ('column','reduce')),
             'use the source column and reduction fixed in the independent case plan')
        if name=='pinch':
            need(rule['column']=='pinch_total_N' and rule['reduce']=='max',
                 'export synchronous two-arm total force in pinch_total_N and take its maximum')
        measured=raw_value(row,table,files,identity)
        minimum=rule.get('min_cycles','')
        if name=='pullout' and row['reduce']=='peak':
            need(minimum,'state min_cycles for each pullout ramp, even for one release')
        if minimum:
            need(name=='pullout' and row['reduce']=='peak' and minimum.isdecimal() and int(minimum)>0,
                 'min_cycles requires a positive count and a pullout release trace')
            need(identity['cycles']>=int(minimum),case+': missing required pullout cycles')
        if name=='pullout':
            row['cycles']=identity['cycles'] if row['reduce']=='peak' else None
        need(value==measured, f'{name}: source value differs from table, measured {measured} {row["unit"]}')
        margin = limit-value if row['bound']=='max' else value-limit
        results.append(dict(row,margin=str(margin),excess=str(max(-margin,0)),ok=margin>=0))
    missing = [list(k) for k in sorted(required.keys()-seen)]
    instance,configuration=identity.get("part",("",""))
    return dict(instance=instance,configuration=configuration,rows=results,missing=missing,valid=not missing and all(r['ok'] for r in results))

def match_targets(proof,targets):
    """Targets belong to the approved design, not to the component's own summary."""
    seen=set()
    measured={(v['case'],v['metric']):v for v in proof['rows']}
    for case,limits in targets.items():
        need(case.strip() and limits,'empty clip target case')
        for metric,limit in limits.items():
            key=(case,metric)
            need(metric in RULES and key in measured,f'missing clip target {case}/{metric}')
            row=measured[key]
            if isinstance(limit,dict):
                need(metric=='pullout' and set(limit)=={'limit','min_cycles'} and
                     type(limit['min_cycles']) is int and 0<limit['min_cycles']<=(row.get('cycles') or 0),
                     case+': missing required pullout cycles')
                limit=limit['limit']
            need(type(limit) in (int,float,Decimal) and scalar(limit)>0 and
                 (row['unit'],row['bound'])==RULES[metric] and scalar(row['limit'])==scalar(limit),
                 f'clip target changed {case}/{metric}: expected {limit}, proof {row["limit"]}')
            seen.add(metric)
    need(RULES.keys()<=seen,'declare all six clip targets independently')
