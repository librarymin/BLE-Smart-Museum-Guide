"""BLE RSSI state logic. No radio or UI dependencies."""
from collections import deque
from dataclasses import asdict, dataclass
from statistics import mean

UUID = '7a1e0001-1234-5678-9abc-def012345678'

@dataclass
class Config:
    threshold: float = -65
    enter: float = -62
    leave: float = -70
    window: int = 5
    hold: float = 1.0
    timeout: float = 5.0

    def validate(self):
        for v in (self.threshold, self.enter, self.leave):
            if not -120 <= v <= -10:
                raise ValueError('RSSI 기준은 -120 ~ -10 dBm 범위로 입력하세요.')
        if self.enter <= self.leave:
            raise ValueError('진입 기준은 이탈 기준보다 커야 합니다. 예: -62 > -70')
        if not 1 <= self.window <= 30:
            raise ValueError('평균 표본 수는 1 ~ 30입니다.')
        if not 0 <= self.hold <= 10 or not 1 <= self.timeout <= 30:
            raise ValueError('유지 시간 0~10초, 미수신 시간 1~30초 범위를 확인하세요.')
        if self.hold >= self.timeout:
            raise ValueError('미수신 시간은 유지 시간보다 길어야 합니다.')
        return self

class Engine:
    def __init__(self, config=None):
        self.cfg = (config or Config()).validate()
        self.samples = deque(maxlen=self.cfg.window)
        self.raw = self.avg = self.last = None
        self.baseline = self.improved = 'WAIT'
        self.pending = None
        self.since = None
        self.count = 0
        self.toggles = {'baseline': 0, 'improved': 0}
        self.events = []
        self.transitions = []

    def change(self, method, state, now, reason):
        old = getattr(self, method)
        if old == state:
            return
        setattr(self, method, state)
        if old in ('NEAR', 'FAR') and state in ('NEAR', 'FAR'):
            self.toggles[method] += 1
        event = dict(t=round(now, 3), method=method, old=old, new=state, reason=reason)
        self.events.append(event)
        self.transitions.append(event)

    def tick(self, now):
        if self.last is not None and now - self.last >= self.cfg.timeout:
            self.change('baseline', 'LOST', now, 'no_callback_timeout')
            self.change('improved', 'LOST', now, 'no_callback_timeout')
            self.samples.clear()
            self.pending = self.since = None
            self.avg = None

    def feed(self, rssi, now):
        self.tick(now)
        self.count += 1
        self.raw, self.last = rssi, now
        self.samples.append(rssi)
        self.avg = mean(self.samples)
        self.change('baseline', 'NEAR' if rssi >= self.cfg.threshold else 'FAR', now, 'raw_threshold')
        if self.improved in ('WAIT', 'LOST'):
            self.change('improved', 'FAR', now, 'received_waiting_for_entry')
        if len(self.samples) < self.cfg.window:
            return
        target = ('NEAR' if self.avg >= self.cfg.enter else None) if self.improved == 'FAR' else ('FAR' if self.avg <= self.cfg.leave else None)
        if target is None:
            self.pending = self.since = None
        else:
            if self.pending != target:
                self.pending, self.since = target, now
            if now - self.since >= self.cfg.hold:
                self.change('improved', target, now, 'average_hysteresis_hold')
                self.pending = self.since = None

    def drain(self):
        result, self.events = self.events, []
        return result

    def snapshot(self, now):
        return dict(raw=self.raw, avg=None if self.avg is None else round(self.avg, 2),
                    age=None if self.last is None else round(now-self.last, 1),
                    baseline=self.baseline, improved=self.improved, count=self.count,
                    toggles=dict(self.toggles), pending=self.pending,
                    ready=len(self.samples) >= self.cfg.window, config=asdict(self.cfg))
