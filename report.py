"""Build a local HTML summary from one recorded run. No fabricated results."""
import argparse
import csv
import html
import json
from pathlib import Path

p=argparse.ArgumentParser(description='CSV 결과를 HTML 표로 정리합니다.')
p.add_argument('folder',type=Path,help='samples.csv가 들어 있는 실행 폴더')
a=p.parse_args(); folder=a.folder
meta=json.loads((folder/'config.json').read_text(encoding='utf-8'))
with (folder/'samples.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
with (folder/'events.csv').open(encoding='utf-8-sig',newline='') as f: events=list(csv.DictReader(f))
if not rows:raise SystemExit('수신 데이터가 없어 결과표를 만들지 않았습니다.')
mode=meta['mode']
if any(r['mode']!=mode for r in rows):raise SystemExit('서로 다른 실행 모드 데이터가 섞였습니다.')
labels=list(dict.fromkeys(r['label'] for r in rows))
tr=[]
for label in labels:
    subset=[r for r in rows if r['label']==label]
    # Drop startup/settling portions for labelled stable-position comparisons only.
    steady=[r for r in subset if float(r['label_elapsed_s'])>=5]
    counts={m:sum(e['label']==label and e['method']==m and e['old'] in ('NEAR','FAR') and e['new'] in ('NEAR','FAR') for e in events) for m in ('baseline','improved')}
    errors=[]
    for m in ('baseline','improved'):
        expected={'near_hold':'NEAR','far_hold':'FAR'}.get(label)
        value=f"{sum(r[m]!=expected for r in steady)/len(steady)*100:.1f}%" if expected and steady else '해당 없음'
        errors.append(value)
    tr.append([label,str(len(subset)),f"{sum(float(r['rssi_dbm']) for r in subset)/len(subset):.1f}",str(counts['baseline']),str(counts['improved']),*errors])
def table(head,body):
 return '<table><tr>'+''.join('<th>'+html.escape(v)+'</th>' for v in head)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(v)+'</td>' for v in row)+'</tr>' for row in body)+'</table>'
page='''<!doctype html><meta charset="utf-8"><title>BLE 실험 결과</title><style>body{font:16px/1.7 'Malgun Gothic',sans-serif;max-width:1100px;margin:40px auto;color:#183247}table{border-collapse:collapse;width:100%;margin:24px 0}td,th{padding:12px;border:1px solid #ccd5df;text-align:left}th{background:#edf2f6}.warn{background:#fff1d8;padding:16px}pre{background:#f4f7f9;padding:20px}</style>'''
page+='<h1>BLE 전시물 근접 안내 결과</h1><p class="warn">'+('DEMO 합성 신호: 실제 BLE 측정 결과가 아닙니다.' if mode!='REAL_BLE' else '실제 BLE 수신 기록. 사용자가 지정한 실험 구간을 기준으로 집계했습니다.')+'</p>'
page+=table(['실험 구간','수신 콜백','평균 RSSI','단순 전환','개선 전환','단순 불일치','개선 불일치'],tr)
page+='<p>전환 수는 NEAR↔FAR 변화만 집계하며 WAIT·LOST 진입은 제외합니다. boundary 구간의 전환 감소를 비교하고 다른 구간을 합쳐 오탐률이라고 부르지 않습니다.</p><p>불일치율은 near_hold/far_hold 구간 시작 후 5초를 제외한 수신 콜백 중 기대 상태와 다른 비율입니다. 거리의 정답 판정이나 시간 비율이 아니며, 신호 미수신 시간은 분모에 포함하지 않습니다. 사용자의 구간 지정이 정확해야 합니다. 같은 라벨의 여러 구간은 합쳐 집계합니다.</p>'
page+='<h2>고정 설정</h2><pre>'+html.escape(json.dumps(meta,ensure_ascii=False,indent=2))+'</pre>'
page+='<h2>해석 시 확인할 내용</h2><p>화면 전환 감소 여부, 접근 후 안내 시작의 지연, 장애물 영향, 미수신 후 복귀를 실제 캡처와 함께 설명하세요. PC 수신 콜백 개수로 송신 패킷 손실률이나 전력 절감량을 계산하지 않습니다.</p>'
(folder/'report.html').write_text(page,encoding='utf-8');print(folder/'report.html')
