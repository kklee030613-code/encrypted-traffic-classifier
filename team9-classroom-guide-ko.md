# 9조 수업 시연 안내

트래픽 대시보드에서 5초 단위의 앱 분류 결과를 확인하고, 분류 결과에 따라 자동 QoS 정책이 어떻게 선택되는지 보여 줍니다.

## 30초 시연 순서

1. `team9-demo.html`을 Edge 또는 Chrome에서 엽니다. 내장 예제는 **재생** 버튼으로 연속 재생하거나 **다음 구간** 버튼으로 5초 구간씩 확인할 수 있습니다.
2. 현재 예측 앱과 업로드·다운로드 추이를 보여 줍니다. **앱별 트래픽 비율**은 최근 12개 구간의 바이트 합계를 기준으로 계산합니다.
3. **QoS 판단**을 보여 줍니다. 같은 앱이 두 번 연속 예측되면 정책 후보가 표시됩니다. 게임과 KakaoTalk는 **DSCP 46** 표시, YouTube는 **5 Mbps** 제한이 후보입니다. 두 번이라는 기준과 정책 값은 수업에서 논의할 초기 설정입니다.
4. **병목 부하**를 조절하고 **QoS 켜짐** 버튼으로 QoS를 켜거나 끕니다. 오른쪽 아래의 지연 값은 10 Mbps 병목에서 게임 패킷의 지연을 계산한 시뮬레이션 결과입니다. 실제 ping은 Windows 테스트에서 따로 측정합니다.

기존 수집 데이터를 보여 주려면 **CSV 열기**에서 `test_output.csv` 또는 `full_features.csv`를 선택합니다. 앱 정보가 `app_label` 열에 들어 있는 파일은 화면에 **수집 라벨**로 표시됩니다. 함께 제공된 `example-predictions.csv`에는 입력 형식을 보여 주기 위한 예제 데이터가 들어 있습니다.

## 발표 멘트

> 저희는 트래픽 대시보드와 자동 QoS 프로토타입을 만들었습니다. 대시보드에서는 5초마다 모델이 어떤 앱으로 분류했는지, 전송량이 어떻게 바뀌는지 볼 수 있습니다. 같은 앱이 두 번 연속 예측되면 QoS 정책 후보가 표시됩니다. 예를 들어 게임은 우선 처리 후보이고, YouTube에는 대역폭 제한을 제안합니다. 화면에 나온 지연은 시뮬레이션 결과입니다. 오늘은 예측 로그에 업로드와 다운로드를 따로 기록할지, 그리고 어느 환경에서 QoS를 켜기 전과 후의 ping을 비교할지 같이 정하면 좋겠습니다.

## 프로젝트의 예측 로그로 시연하기

프로젝트 루트에서 다음 명령을 실행합니다. `Wi-Fi`는 테스트 PC의 네트워크 인터페이스 이름으로 바꿀 수 있습니다. 캡처 파일을 재생하려면 `--iface "Wi-Fi"` 대신 `--pcap <캡처 파일 경로>`를 사용합니다.

```powershell
python -m src.live_predict --model models/window_model.joblib --iface "Wi-Fi" --log demo/team9-predictions.csv
```

대시보드의 **CSV 열기**에서 생성된 `demo/team9-predictions.csv`를 선택합니다. 대시보드와 QoS 스크립트는 `predicted` 열의 구간별 예측값을 읽습니다. 현재 예측 로그에는 총 바이트 수만 기록되므로, 그래프에는 전체 전송률이 표시됩니다. [프로젝트의 live_predict.py](https://github.com/kklee030613-code/encrypted-traffic-classifier/blob/main/src/live_predict.py)

## 팀에서 논의할 사항

- **예측 로그 형식**. 업로드와 다운로드를 따로 표시하려면 `send_bytes`와 `recv_bytes`를 기록합니다. 여러 캡처를 한 파일로 합칠 때는 `pcap_filename`으로 구분할 수 있습니다. 현재 QoS 판단은 인접한 예측 기록 두 건을 사용합니다. 빈 구간도 기록하면 그 구간에서 연속 횟수를 초기화할 수 있습니다.
- **실시간 연동과 앱별 비율**. 현재 시연 페이지는 CSV를 한 행씩 재생합니다. 실시간으로 연동할 때는 예측 프로세스에서 같은 형식의 기록을 대시보드로 계속 보내는 방안을 논의할 수 있습니다. 현재 앱별 비율은 각 5초 구간의 전체 바이트를 해당 구간의 앱 하나에 배정한 추정치입니다. 여러 앱을 동시에 쓰는 상황에서는 이 점을 고려해 결과를 해석합니다.
- **QoS 테스트 환경**. Windows 정책은 프로세스에 매칭되며 PC의 송신 트래픽에 적용됩니다. YouTube와 일반 웹페이지가 같은 브라우저 프로세스를 사용하면 그 프로세스의 송신 트래픽 전체가 제한 대상이 됩니다. 제한 실험에는 전용 테스트 프로세스를 쓰거나, 통제된 Linux 게이트웨이에서 트래픽을 구분하는 방안을 논의할 수 있습니다. DSCP에 따른 지연 변화는 병목 장비가 해당 표시를 스케줄링에 반영하는지에 달려 있습니다. [Microsoft QoS 정책 문서](https://learn.microsoft.com/windows-server/networking/technologies/qos/qos-policy-top)

## Windows에서 QoS 정책 확인하기

시연 패키지의 압축을 풀고 해당 폴더에서 Windows PowerShell을 엽니다. 아래 명령은 CSV의 마지막 두 행을 읽어 정책 후보를 미리 보여 줍니다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\team9-qos.ps1 -PredictionCsv .\example-predictions.csv
```

예제의 마지막 두 행은 모두 `game`입니다. 미리보기에는 DSCP 46이 표시되며 실행 파일 경로를 지정하라는 안내가 나옵니다. 테스트 PC에서 실제 적용을 확인하려면 관리자 권한으로 Windows PowerShell을 열고 `C:\Lab\game.exe`를 테스트 프로그램의 전체 경로로 바꿉니다.

**정책 적용 및 상태 확인**

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\team9-qos.ps1 -Mode Apply -PredictionCsv .\example-predictions.csv -GameExe 'C:\Lab\game.exe'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\team9-qos.ps1 -Mode Status
```

스크립트는 호출할 때마다 최신 기록을 한 번 읽습니다. 지속해서 정책을 갱신하려면 예측 프로세스에서 새 구간이 기록될 때 스크립트를 호출하는 방식으로 연결합니다. 5 Mbps 제한을 확인하려면 예제 CSV의 마지막 두 행을 `youtube`로 바꾸고, 업로드 부하를 만드는 테스트 프로그램의 경로를 `-VideoTestExe`로 지정합니다.

**실측 ping 비교**

정책을 적용하거나 해제한 뒤에는 테스트 연결을 새로 맺습니다. 같은 PC, 네트워크, 대상, 업로드 부하에서 QoS를 끈 상태와 켠 상태로 각각 `ping -n 20 <실험망 내 대상>`을 실행하고 평균 지연과 패킷 손실률을 기록합니다. Ping은 공유 병목의 상태를 보는 참고값입니다. 게임 패킷에 DSCP가 표시됐는지 확인하려면 해당 게임 흐름을 별도로 확인합니다. 지연 차이가 없을 때도 측정값을 그대로 기록합니다. [Microsoft New-NetQosPolicy 문서](https://learn.microsoft.com/en-us/powershell/module/netqos/new-netqospolicy)

**시연용 임시 정책 해제**

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\team9-qos.ps1 -Mode Clear
```
