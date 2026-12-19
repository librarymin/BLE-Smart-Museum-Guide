"""Reproduce slide 11. Synthetic data only; no Bluetooth hardware used."""
from core import Engine
from pathlib import Path
import json
engine=Engine()
for i in range(40): engine.feed(-50,i*.1)
before=dict(engine.toggles)
for i in range(40,340):engine.feed(-64 if i%2 else -66,i*.1)
result={'mode':'DEMO_SYNTHETIC','description':'4s at -50dBm; 30s alternating -66/-64dBm at 0.1s intervals; default Config', 'boundary_transitions':{k:engine.toggles[k]-before[k] for k in before},'boundary_final_state':engine.improved}
engine.tick(39)
result['after_timeout']={'baseline':engine.baseline,'improved':engine.improved}
p=Path(__file__).resolve().parent/'results'/'DEMO_SYNTHETIC'/'logic_verification.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2));print(p)
