"""Local web UI + actual BLE advertising scanner. --demo is synthetic, always labelled."""
import argparse
import asyncio
import csv
import json
import math
import random
import statistics
import sys
import threading
import time
import webbrowser
from collections import deque
from dataclasses import asdict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

if sys.platform == 'win32':
    sys.coinit_flags = 0
from core import Config, Engine, UUID

ROOT = Path(__file__).resolve().parent
LABELS = {'unlabelled', 'near_hold', 'far_hold', 'boundary', 'approach', 'leave', 'signal_off'}

class Lab:
    def __init__(self, demo=False, output=None):
        self.demo = demo
        self.mode = 'DEMO_SYNTHETIC' if demo else 'REAL_BLE'
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.started = time.monotonic()
        self.engine = Engine()
        self.history = deque(maxlen=1000)
        self.notices = deque(maxlen=12)
        self.target = None
        self.label = 'unlabelled'
        self.label_start = 0
        self.cal = {'near': [], 'far': []}
        self.capture = None
        self.capture_end = 0
        self.status = 'STARTING'
        self.error = ''
        self.base = Path(output) if output else ROOT / 'results' / self.mode
        self.active = False
        self.new_run()

    def clock(self):
        return time.monotonic() - self.started

    def new_run(self, cfg=None):
        with self.lock:
            if self.active:
                self.finish()
            self.engine = Engine(cfg or self.engine.cfg)
            self.history.clear()
            self.label = 'unlabelled'
            self.label_start = self.clock()
            self.target = None
            self.run_start = self.clock()
            self.folder = self.base / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            self.folder.mkdir(parents=True, exist_ok=True)
            self.f = (self.folder/'samples.csv').open('w', encoding='utf-8-sig', newline='')
            self.w = csv.writer(self.f)
            self.w.writerow(['time','elapsed_s','mode','label','label_elapsed_s','address','rssi_dbm','mean_dbm','baseline','improved'])
            self.ef = (self.folder/'events.csv').open('w', encoding='utf-8-sig', newline='')
            self.ew = csv.writer(self.ef)
            self.ew.writerow(['time','elapsed_s','mode','label','method','old','new','reason'])
            (self.folder/'config.json').write_text(json.dumps({'mode':self.mode,'uuid':UUID,'config':asdict(self.engine.cfg),'calibration_medians':self.calibration()['medians']},ensure_ascii=False,indent=2),encoding='utf-8')
            self.active = True
            self.note('새 기록 시작. 기준값과 카운터를 고정하여 비교합니다.')

    def note(self, msg):
        self.notices.appendleft(datetime.now().strftime('%H:%M:%S')+' '+msg)

    def events(self):
        for ev in self.engine.drain():
            self.ew.writerow([datetime.now().isoformat(timespec='milliseconds'), round(ev['t']-self.run_start,3),self.mode,self.label,ev['method'],ev['old'],ev['new'],ev['reason']])
            self.note(f"{ev['method']}: {ev['old']} → {ev['new']}")
        self.ef.flush()

    def sample(self, address, rssi):
        with self.lock:
            if not self.active or not -127 < rssi < 0:
                return
            if self.target is None:
                self.target = address
                self.note('대상 고정: '+address)
            if self.target != address:
                self.error = '같은 UUID의 다른 기기가 감지되어 제외했습니다. 실험 광고는 폰 1대만 켜세요.'
                return
            now = self.clock()
            if self.capture and now < self.capture_end:
                self.cal[self.capture].append(rssi)
            self.engine.feed(rssi, now)
            self.events()
            snap = self.engine.snapshot(now)
            self.history.append([round(now-self.run_start,3),rssi,snap['avg']])
            self.w.writerow([datetime.now().isoformat(timespec='milliseconds'),round(now-self.run_start,3),self.mode,self.label,round(now-self.label_start,3),address,rssi,snap['avg'],snap['baseline'],snap['improved']])
            self.f.flush()

    def tick(self):
        with self.lock:
            if not self.active:
                return
            now = self.clock()
            self.engine.tick(now)
            self.events()
            if self.capture and now >= self.capture_end:
                self.note(f'{self.capture} 보정 측정 완료: {len(self.cal[self.capture])}개 콜백')
                self.capture = None

    def calibration(self):
        med = {k:round(statistics.median(v),1) if v else None for k,v in self.cal.items()}
        n,f = med['near'], med['far']
        proposal = None
        warning = '가까운 위치와 먼 위치를 각각 15초 측정하세요.'
        if all(len(v)>=5 for v in self.cal.values()):
            if n-f >= 6:
                mid = round((n+f)/2,1)
                proposal={'threshold':mid,'enter':round(mid+2,1),'leave':round(mid-2,1)}
                warning='초기 후보값입니다. 위치별 분포가 겹칠 수 있으니 독립 실험으로 검증하세요.'
            else:
                warning='두 위치의 중앙값 차이가 6 dB 미만이거나 순서가 반대입니다. 위치·폰 방향·송신 출력을 고정하고 다시 측정하세요.'
        return dict(medians=med, counts={k:len(v) for k,v in self.cal.items()},proposal=proposal,warning=warning,
                    capturing=self.capture,remaining=max(0,round(self.capture_end-self.clock())) if self.capture else 0)

    def snapshot(self):
        with self.lock:
            return dict(mode=self.mode,status=self.status,error=self.error,target=self.target,uuid=UUID,
                        elapsed=round(self.clock()-self.run_start,1),label=self.label,
                        **self.engine.snapshot(self.clock()),history=list(self.history),notices=list(self.notices),
                        calibration=self.calibration(),folder=str(self.folder))

    def action(self, obj):
        with self.lock:
            act=obj.get('action')
            if act=='label':
                label=obj.get('value')
                if label not in LABELS: raise ValueError('알 수 없는 실험 구간입니다.')
                self.label=label; self.label_start=self.clock()
                self.ew.writerow([datetime.now().isoformat(timespec='milliseconds'),round(self.clock()-self.run_start,3),self.mode,label,'MARKER','','','manual_label'])
                self.ef.flush();self.note('실험 구간: '+label)
            elif act=='calibrate':
                if obj.get('value') not in ('near','far'): raise ValueError('보정 위치 오류')
                self.capture=obj['value'];self.cal[self.capture]=[];self.capture_end=self.clock()+15
                self.note(self.capture+' 보정 측정 시작 (15초)')
            elif act in ('config','reset','use_calibration'):
                if self.capture: raise ValueError('보정 측정이 끝난 뒤 실행하세요.')
                c=asdict(self.engine.cfg)
                if act=='config':
                    for k in c:
                        c[k]=int(obj[k]) if k=='window' else float(obj[k])
                    if not all(math.isfinite(v) for v in c.values()):raise ValueError('유한한 숫자를 입력하세요.')
                if act=='use_calibration':
                    proposal=self.calibration()['proposal']
                    if not proposal:raise ValueError('유효한 보정 측정값이 없습니다.')
                    c.update(proposal)
                self.new_run(Config(**c).validate())
            elif act=='save':
                self.save_summary(); self.note('현재 요약 저장. 기록은 계속됩니다.')
            else:raise ValueError('알 수 없는 요청입니다.')

    def save_summary(self):
        s=dict(mode=self.mode,elapsed_s=round(self.clock()-self.run_start,2),callbacks=self.engine.count,
               near_far_transitions=self.engine.toggles,config=asdict(self.engine.cfg),
               interpretation='NEAR/FAR 전환 수는 오탐률이 아닙니다. 같은 boundary 구간끼리 비교하세요. 콜백 수는 무선 패킷 수가 아닙니다.')
        (self.folder/'summary.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8')

    def finish(self):
        if self.active:
            self.save_summary(); self.f.close();self.ef.close();self.active=False

async def scanner(lab):
    if lab.demo:
        lab.status='DEMO_RUNNING'
        rng=random.Random(42)
        while not lab.stop.is_set():
            t=lab.clock()%50
            if t<10:r=-85+rng.gauss(0,2)
            elif t<20:r=-52+rng.gauss(0,2)
            elif t<35:r=-65+rng.gauss(0,4)
            elif t<43:r=-86+rng.gauss(0,2)
            else:r=None
            if r is not None:lab.sample('DEMO_ONLY',round(r))
            lab.tick();await asyncio.sleep(.25)
        return
    try:
        from bleak import BleakScanner
        def callback(device, adv):
            # Service UUID is the exhibit identifier. Never infer identity from RSSI.
            if UUID in [u.lower() for u in adv.service_uuids]:
                lab.sample(device.address,adv.rssi)
        async with BleakScanner(detection_callback=callback,service_uuids=[UUID]):
            lab.status='SCANNING'
            while not lab.stop.is_set():
                lab.tick();await asyncio.sleep(.2)
    except Exception as exc:
        with lab.lock:
            lab.status='ERROR';lab.error=f'{type(exc).__name__}: {exc}'
            lab.note('스캔 중단. PC Bluetooth·드라이버·설치를 확인한 뒤 프로그램을 다시 실행하세요.')
            # Let any old signal expire instead of leaving the exhibit visible forever.
        while not lab.stop.is_set():
            lab.tick();await asyncio.sleep(.2)

def run():
    parser=argparse.ArgumentParser()
    parser.add_argument('--demo',action='store_true',help='synthetic preview only, not measured BLE')
    parser.add_argument('--port',type=int,default=8766)
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    lab=Lab(args.demo,args.output)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def send(self,code,payload,kind='application/json; charset=utf-8'):
            body=payload if isinstance(payload,bytes) else json.dumps(payload,ensure_ascii=False).encode()
            self.send_response(code);self.send_header('Content-Type',kind)
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            path=urlsplit(self.path).path
            if path=='/api/state':self.send(200,lab.snapshot())
            elif path=='/':self.send(200,(ROOT/'web/index.html').read_bytes(),'text/html; charset=utf-8')
            else:self.send(404,{'error':'not found'})
        def do_POST(self):
            origin=self.headers.get('Origin')
            if origin and origin not in (f'http://127.0.0.1:{args.port}',f'http://localhost:{args.port}'):
                self.send(403,{'error':'local origin required'});return
            try:
                if self.path!='/api/action':self.send(404,{'error':'not found'});return
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<4096:raise ValueError('요청 크기 오류')
                obj=json.loads(self.rfile.read(length));lab.action(obj)
                self.send(200,{'ok':True})
            except (ValueError,KeyError,TypeError) as e:self.send(400,{'error':str(e)})
    try:server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        lab.finish();raise
    thread=threading.Thread(target=lambda:asyncio.run(scanner(lab)),daemon=True);thread.start()
    url=f'http://127.0.0.1:{args.port}'
    print(f'{lab.mode} | {url}\nUUID: {UUID}\nResults: {lab.folder}\nStop: Ctrl+C',flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:pass
    finally:
        server.server_close();lab.stop.set();thread.join(timeout=8)
        with lab.lock:lab.finish()
        print('종료. CSV와 요약 파일을 저장했습니다.')

if __name__=='__main__':run()
