"""Windows 11 + Python 3.11+ + Bleak; real BLE only (no simulated results)."""
import asyncio
import csv
import sys
from datetime import datetime
from pathlib import Path
from time import perf_counter

if sys.platform == 'win32':
    sys.coinit_flags = 0
from bleak import BleakClient, BleakScanner

SERVICE = '12345678-1234-5678-1234-56789abcdef0'
STATE = '12345678-1234-5678-1234-56789abcdef1'


class Recorder:
    def __init__(self):
        folder = Path(__file__).resolve().parent / 'results'
        folder.mkdir(exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.path = folder / f'ble_{stamp}.csv'
        self.file = self.path.open('w', newline='', encoding='utf-8-sig')
        self.writer = csv.writer(self.file)
        self.writer.writerow(['time', 'operation', 'expected_hex', 'actual_hex',
                              'result', 'elapsed_ms', 'detail'])

    def record(self, operation, expected='', actual='', result='', ms='', detail=''):
        if self.file.closed:
            return
        self.writer.writerow([datetime.now().isoformat(timespec='milliseconds'),
                              operation, expected, actual, result, ms, detail])
        self.file.flush()


def display(data):
    return {b'\x00': 'OFF (00)', b'\x01': 'ON (01)'}.get(
        bytes(data), f'Unexpected value: {bytes(data).hex(" ")} (use HEX 00/01)')


async def ask(prompt):
    return (await asyncio.to_thread(input, prompt)).strip().lower()


async def read_state(client, log):
    start = perf_counter()
    value = bytes(await client.read_gatt_char(STATE, use_cached=False))
    ms = round((perf_counter() - start) * 1000, 3)
    log.record('READ', actual=value.hex(), result='OK', ms=ms)
    print(f'PHONE -> PC: {display(value)} | read {ms:.2f} ms')
    return value


async def write_verify(client, log, state):
    expected = bytes([state])
    start = perf_counter()
    await client.write_gatt_char(STATE, expected, response=True)
    actual = bytes(await client.read_gatt_char(STATE, use_cached=False))
    ms = round((perf_counter() - start) * 1000, 3)
    ok = actual == expected
    log.record('WRITE_READ', expected.hex(), actual.hex(),
               'PASS' if ok else 'FAIL', ms)
    print(f'PC -> PHONE: {expected.hex()} | PHONE -> PC: {display(actual)}'
          f' | {"PASS" if ok else "FAIL"} | write+read {ms:.2f} ms')
    return ok, ms


async def select_device():
    print('\nScanning for 10 seconds... Keep phone advertising.')
    found = await BleakScanner.discover(timeout=10, return_adv=True)
    candidates = [(d, a) for d, a in found.values()
                  if SERVICE in [s.lower() for s in a.service_uuids]]
    if not candidates:
        print('Target service not found. Check Advertiser Service UUID, Bluetooth and permissions.')
        print('No other nearby devices will be connected.')
        return None
    for index, (device, adv) in enumerate(candidates, 1):
        print(f'{index}. {adv.local_name or device.name or "Unnamed"}'
              f' | {device.address} | RSSI {adv.rssi} dBm')
    choice = await ask('Select YOUR phone number (Enter cancels): ')
    if not choice.isdigit() or not 1 <= int(choice) <= len(candidates):
        return None
    return candidates[int(choice) - 1][0]


async def session(device, log):
    def disconnected(_):
        print('\n[DISCONNECTED] If waiting at the menu, press Enter.')
        log.record('DISCONNECT', result='EVENT')

    async with BleakClient(device, disconnected_callback=disconnected,
                           winrt={'use_cached_services': False}, timeout=25) as client:
        log.record('CONNECT', result='OK')
        print('\n[CONNECTED] Discovered target service:')
        service = client.services.get_service(SERVICE)
        if service is None:
            raise RuntimeError('Custom service missing. Enable your GATT server configuration.')
        for char in service.characteristics:
            print(f'  {char.uuid} | {", ".join(char.properties)}')
        char = service.get_characteristic(STATE)
        if char is None or not {'read', 'write'} <= set(char.properties):
            raise RuntimeError('State characteristic needs Read + Write properties.')
        await read_state(client, log)
        while client.is_connected:
            command = await ask('\n[r] Read  [1] ON  [0] OFF  [t] 20 trials  [d] Disconnect  [q] Quit\n> ')
            if command in ('q', 'd'):
                return command
            if not client.is_connected:
                break
            if command == 'r':
                await read_state(client, log)
            elif command in ('0', '1'):
                await write_verify(client, log, int(command))
            elif command == 't':
                durations, passed = [], 0
                for trial in range(20):
                    print(f'{trial + 1:02}/20 ', end='')
                    ok, ms = await write_verify(client, log, (trial + 1) % 2)
                    passed += int(ok)
                    durations.append(ms)
                    await asyncio.sleep(0.3)
                summary = (f'{passed}/20 PASS; mean write+read '
                           f'{sum(durations)/len(durations):.2f} ms')
                print(summary)
                log.record('SUMMARY', result=f'{passed}/20', detail=summary)
            elif command:
                print('Enter r, 1, 0, t, d or q.')
    return 'd'


async def main():
    log = Recorder()
    print('BLE Smart Museum Guide | GATT virtual device lab')
    print(f'CSV: {log.path}')
    try:
        while True:
            try:
                device = await select_device()
                if device and await session(device, log) == 'q':
                    break
            except Exception as exc:
                log.record('ERROR', result=type(exc).__name__, detail=str(exc))
                print(f'ERROR: {type(exc).__name__}: {exc}')
                print('Check phone GATT server/advertising. Restart advertising before reconnecting.')
            if await ask('\nEnter to scan again, q to quit: ') == 'q':
                break
    finally:
        log.file.close()
        print(f'Saved: {log.path}')


if __name__ == '__main__':
    if sys.platform == 'win32':
        sys.coinit_flags = 0
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('\nStopped.')
