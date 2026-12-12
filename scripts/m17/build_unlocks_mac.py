"""M17: build a token-unlock calendar from DefiLlama's published emissions-adapter outputs.

Input: raw/<protocol>.json, fetched from https://defillama-datasets.llama.fi/emissions/<protocol>
(the per-protocol output of DefiLlama's emissions-adapters, the list from emissionsProtocolsList).
Uses only schedule fields (metadata.unlockEvents, documentedData, supply). Price fields
(unlockUsdChart) are never read.

Outputs: unlock_events.csv, protocol_meta.csv, failures.csv, section_check.csv
"""
import csv, glob, json, os
from collections import defaultdict
from datetime import datetime, timezone

WEEK = 7 * 86400
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


events, meta, failures, checks = [], [], [], []
protocols = json.load(open('protocols_list.json'))

for p in protocols:
    try:
        d = json.load(open(f'raw/{p}.json'))
        md = d['metadata']
        ue = md.get('unlockEvents') or []
        token = md.get('token', '')
        gecko = d.get('gecko_id') or ''
        doc_labels = [s['label'] for s in d.get('documentedData', {}).get('data', [])]
        comp_sections = list(((d.get('componentData') or {}).get('sections') or {}).keys())
        notes = ' | '.join(md.get('notes') or [])
        sched_total = defaultdict(float)
        cats = {}

        # cliffs: one row per (timestamp, recipient)
        cl = defaultdict(float)
        for e in ue:
            for a in e.get('cliffAllocations', []):
                cl[(int(float(e['timestamp'])), a['recipient'], a.get('category', ''))] += float(a.get('amount') or 0)
        for (ts, rec, cat), amt in sorted(cl.items()):
            events.append(dict(protocol=p, name=d.get('name', ''), token=token, gecko_id=gecko,
                               type='cliff', date=iso(ts), start='', end='', category=cat, section=rec,
                               amount=amt, rate_per_week='', data_basis='documented_schedule', notes=''))
            sched_total[rec] += amt
            cats[rec] = cat

        # linear: piecewise segments per recipient; each event sets the recipient's rate
        lin = defaultdict(list)
        for e in ue:
            for a in e.get('linearAllocations', []):
                lin[a['recipient']].append((int(float(e['timestamp'])), a))
        for rec, lst in lin.items():
            lst.sort(key=lambda x: x[0])
            segs = []
            for i, (ts, a) in enumerate(lst):
                rate = float(a.get('newRatePerWeek') or 0)
                end = float(a.get('endTimestamp') or ts)
                if i + 1 < len(lst):
                    end = min(end, lst[i + 1][0])
                if rate > 0 and end > ts:
                    if segs and segs[-1][1] == ts and abs(segs[-1][2] - rate) < 1e-9:
                        segs[-1][1] = end  # merge same-rate neighbours
                    else:
                        segs.append([ts, end, rate, a.get('category', '')])
            for s, en, rate, cat in segs:
                amt = rate * (en - s) / WEEK
                events.append(dict(protocol=p, name=d.get('name', ''), token=token, gecko_id=gecko,
                                   type='linear', date=iso(s), start=iso(s), end=iso(en), category=cat,
                                   section=rec, amount=round(amt, 6), rate_per_week=rate,
                                   data_basis='documented_schedule',
                                   notes='amount = rate_per_week x weeks (rates rounded by DefiLlama)'))
                sched_total[rec] += amt
                cats[rec] = cat

        # cross-check against documentedData final cumulative per section
        doc_final = {}
        for s in d.get('documentedData', {}).get('data', []):
            if s['data']:
                doc_final[s['label']] = s['data'][-1].get('unlocked') or 0
        for lab in sorted(set(doc_final) | set(sched_total)):
            df, st = doc_final.get(lab), sched_total.get(lab)
            checks.append(dict(protocol=p, section=lab, category=cats.get(lab, ''),
                               chart_final_unlocked=df if df is not None else '',
                               schedule_events_total=round(st, 2) if st is not None else '',
                               ratio=round(st / df, 4) if df and st is not None else '',
                               in_schedule=st is not None, in_chart=df is not None))

        sm = d.get('supplyMetrics') or {}
        only_chart = [l for l in doc_labels if l not in sched_total]
        meta.append(dict(protocol=p, name=d.get('name', ''), token=token, gecko_id=gecko,
                         chain=d.get('chainName', ''), protocol_category=d.get('protocolCategory', ''),
                         total_supply=md.get('total', ''), max_supply=sm.get('maxSupply', ''),
                         adjusted_supply=sm.get('adjustedSupply', ''), tbd_amount=sm.get('tbdAmount', ''),
                         incentive_amount=sm.get('incentiveAmount', ''),
                         n_cliff_rows=sum(1 for k in cl), n_schedule_sections=len(sched_total),
                         sections_only_in_chart='; '.join(only_chart),
                         componentData_sections='; '.join(comp_sections),
                         adapter_version=d.get('version', ''),
                         incentivesOnly=md.get('incentivesOnly', ''),
                         incompleteSections=json.dumps(md['incompleteSections']) if md.get('incompleteSections') else '',
                         sources='not published in dataset', notes=notes))
        if not ue:
            failures.append(dict(protocol=p, error='no unlockEvents in published output'))
    except Exception as ex:
        failures.append(dict(protocol=p, error=f'{type(ex).__name__}: {str(ex).splitlines()[0][:200]}'))


def write(fn, rows):
    with open(fn, 'w', newline='') as f:
        if not rows:
            f.write('protocol,error\n'); return
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


events.sort(key=lambda r: (r['protocol'], r['section'], r['date']))
TODAY = '2026-12-11'
maxsup = {m['protocol']: (m['max_supply'] or m['total_supply'] or 0) for m in meta}
prev = {}
gaps = defaultdict(list)
for r in events:
    if r['type'] == 'cliff':
        k = (r['protocol'], r['section'])
        t = datetime.strptime(r['date'], '%Y-%m-%dT%H:%M:%SZ')
        if k in prev:
            gaps[k].append((t - prev[k]).total_seconds() / 86400)
        prev[k] = t
for r in events:
    ms = float(maxsup.get(r['protocol']) or 0)
    r['pct_of_max_supply'] = round(100 * float(r['amount']) / ms, 6) if ms else ''
    g = sorted(gaps.get((r['protocol'], r['section']), []))
    r['section_n_cliffs'] = len(g) + 1 if r['type'] == 'cliff' else ''
    r['section_median_gap_days'] = round(g[len(g) // 2], 2) if (r['type'] == 'cliff' and g) else ''
    r['after_2026_12_11'] = r['date'][:10] > TODAY
events.sort(key=lambda r: (r['protocol'], r['date'], r['section']))
write('unlock_events.csv', events)
write('protocol_meta.csv', meta)
write('failures.csv', failures)
write('section_check.csv', checks)
print('protocols', len(protocols), 'meta', len(meta), 'failures', len(failures), 'events', len(events))
