# BLE GATT 가상 장치 제어 실습

PC와 Android 폰 사이에서 실제 BLE 통신을 사용합니다. 폰은 nRF Connect의 GATT 서버, PC는 Python 클라이언트입니다. 상태 00=OFF, 01=ON입니다. 실제 조명이나 폰의 시스템 설정을 제어하지 않습니다. 별도 페어링 없이 인증을 요구하지 않는 테스트 특성을 사용합니다. 민감한 정보는 넣지 마세요.

## 1. 준비
- Windows 11 PC, 작동하는 Bluetooth 어댑터와 안테나
- Python 3.11 이상 (명령 프롬프트에서 `py --version` 확인)
- Android: Nordic Semiconductor의 nRF Connect for Mobile
- 폰과 PC Bluetooth 켜기, 앱의 주변 기기 권한 허용
- 실습 중 폰 화면과 앱을 켜 두기
- ZIP 압축을 풀고 해당 폴더에서 터미널을 열기. Colab/WSL이 아닌 Windows 터미널에서 실행합니다.

## 2. 폰 GATT 서버 설정
앱 버전에 따라 버튼 위치/명칭이 다를 수 있습니다. 메뉴에서 Configure GATT server를 찾습니다.
1. 새 서버 구성을 만들고 이름을 BLE-Lab으로 지정합니다. 이 구성을 선택한 상태로 둡니다.
2. Add Service -> Custom service. Primary 서비스로 다음 UUID를 입력합니다.
   12345678-1234-5678-1234-56789abcdef0
3. 그 서비스에 Add Characteristic으로 다음 UUID를 추가합니다.
   12345678-1234-5678-1234-56789abcdef1
4. Properties: Read와 Write를 선택합니다. Write Without Response만 선택하면 안 됩니다.
5. Permissions 항목이 있으면 일반 Read와 Write를 허용합니다. 암호화/인증 요구 옵션은 이 실습에서는 선택하지 않습니다.
6. 초기값을 HEX 형식으로 00으로 지정합니다. 문자 '00'은 30 30이고, 숫자 0 한 바이트는 00입니다. 초기값 항목이 보이지 않으면 비워 두고 PC 연결 후 0 명령으로 초기화할 수 있습니다.
7. 저장합니다.

## 3. 폰 광고 설정
Advertiser 탭의 +로 광고를 추가합니다.
- 이름은 목록 관리용으로 BLE-Lab 등 지정해도 됩니다.
- Advertising data에 Service UUID / Complete list of 128-bit Service UUIDs 항목으로 위 서비스 UUID(끝 f0)를 넣습니다.
- Connectable 옵션을 켭니다.
- 우선 기기 이름이나 다른 광고 데이터는 넣지 않습니다. 128-bit UUID와 긴 이름을 함께 넣으면 광고 공간이 부족할 수 있습니다.
- 저장 후 광고를 시작합니다. GATT 서버 구성과 광고 설정은 별개입니다. 둘 다 필요합니다.

## 4. PC 실행
해당 폴더의 Windows 터미널에서 순서대로 실행합니다.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ble_lab.py
```

가상환경을 activate하지 않으므로 PowerShell 실행 정책을 변경할 필요가 없습니다.
스캔 뒤 YOUR phone 목록에서 본인의 폰 번호를 입력합니다.
- r: 폰의 현재 값 읽기
- 1: ON을 쓰고 다시 읽어서 비교
- 0: OFF를 쓰고 다시 읽어서 비교
- t: ON/OFF 20회 교대 쓰기 및 읽기 검증 (마지막은 OFF)
- d: 연결 해제 후 다시 검색 가능
- q: 종료

폰에서는 연결된 PC의 SERVER 탭/로그에서 로컬 특성 값과 읽기·쓰기 요청을 확인합니다. 폰 쪽에서 로컬 값을 편집할 수 있는 UI가 있으면 HEX 01로 바꾼 뒤 PC에서 r을 눌러 확인할 수 있습니다. PC가 보낸 쓰기 요청도 폰 로그에 나타납니다.

## 5. 권장 실행 순서와 캡처
1. 폰의 서비스 UUID, 특성 UUID, Read/Write 설정 화면 캡처.
2. PC에서 폰 발견 및 연결, 서비스 탐색 화면 캡처.
3. PC에서 0 -> r -> 1 -> r 순서로 실행하고 폰 로그와 함께 캡처.
4. t 실행: PASS 개수, 쓰기+읽기 평균 시간을 캡처.
5. 1로 바꾼 뒤 d로 연결 해제. 폰에서 광고를 다시 시작하고 재검색·연결하여 초기값 확인.
6. 선택 실험: 연결 중 폰 Bluetooth를 꺼 보고 PC 오류/연결 해제를 기록. 다시 켜고 서버·광고 상태 확인 후 재검색.

nRF Connect는 연결된 기기마다 서비스 사본을 만듭니다. 재연결 시 값이 초기화될 수 있으므로 유지된다고 가정하지 말고 실제 관측 결과를 기록하세요. 광고를 중지하는 것과 기존 연결을 끊는 것은 다릅니다.

## 6. 결과 해석
results 폴더에 실행마다 CSV가 생성됩니다. 기록은 실제 실행에서만 생성되며 예시 결과 파일은 제공하지 않습니다.
WRITE_READ의 elapsed_ms는 PC에서 쓰기 요청 시작부터 읽기 응답을 받을 때까지의 앱 관측 시간입니다. 순수 무선 지연이나 단방향 전송 시간이 아닙니다. PASS는 쓴 값과 다시 읽은 값이 같다는 뜻이며 보안성 검증을 뜻하지 않습니다.
20회 시험 중 통신 예외가 나면 해당 시험은 중단되고 ERROR가 기록됩니다. 완료된 행 수와 오류를 함께 보고하고 중단된 시험을 20회 성공으로 쓰지 마세요.
폰은 가상 상태값을 저장하고 PC는 비교·기록을 구현합니다. nRF Connect가 제공하는 서버 기능과 직접 작성한 PC 기능을 제출물에서 구분하세요.

PPT 구성 제안: 목적/역할 -> GATT 구성 -> 구현한 PC 기능 -> 읽기/쓰기 실행 -> 반복 검증 결과 -> 재연결 실험 -> 한계.

## 7. 문제 해결
- py가 없으면 Python 설치 후 터미널을 다시 엽니다.
- 대상이 없으면 광고 데이터에 끝 f0 서비스 UUID가 들어 있는지 확인합니다. GATT 서버에만 추가하면 스캔 필터에 잡히지 않습니다.
- 연결 실패: Connectable, 앱 권한, 서버 구성 선택, 다른 PC/앱 연결 여부 확인.
- 특성이 없으면 UUID 끝 f1 확인. 서버 수정 전 연결 해제, 광고 재시작 후 다시 연결.
- 쓰기 거부: Properties와 Permissions 모두 Read/Write 허용 확인.
- 읽은 값이 30/31 또는 3030이면 문자로 입력한 것입니다. HEX 00/01 사용.
- write 후 FAIL이면 폰 SERVER 값과 로그를 캡처하여 확인합니다. 프로그램은 불일치를 성공으로 처리하지 않습니다.
- 연결이 끊긴 뒤 입력 대기 중이면 Enter를 누릅니다.

## 검증 범위 및 출처
이 패키지는 코드 구문과 가짜 전송 객체를 이용한 성공/불일치 판정 검사를 거쳤습니다. 제작 환경에는 사용자의 Bluetooth 하드웨어가 없어 실제 무선 연결은 검증하지 못했습니다. 사용자 PC와 폰에서 실행 확인이 필요합니다.
https://github.com/nordicsemi/Android-nRF-Connect/blob/main/documentation/README.md
https://bleak.readthedocs.io/en/latest/api/client.html
