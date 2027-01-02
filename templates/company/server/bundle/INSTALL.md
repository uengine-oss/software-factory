# 물당번 기업용 설치와 버전 올리기

리눅스 서버 한 대에서 물당번 기업용과 PostgreSQL을 사용하는 설치 방법을 안내합니다. 명령에 있는 `1.1.0`은 받은 제품의 버전 번호로 바꿉니다.

## 1. 설치 준비

| 항목 | 요구 사항 |
|---|---|
| JRE 또는 JDK | 17 이상. 장기간 운영할 서버에는 21이나 25를 권장합니다. |
| PostgreSQL | 15 이상. 물당번 전용 데이터베이스와 계정이 필요합니다. |
| 리눅스 | 메모리 1GB 이상. systemd가 있으면 서버 부팅 시 자동으로 실행할 수 있습니다. |

오늘 날짜와 작업 기한은 서버의 시계를 기준으로 계산합니다. 서버의 시간대가 사용할 시간대와 다르면 먼저 맞춥니다.

```bash
sudo timedatectl set-timezone Asia/Seoul
```

물당번 전용 데이터베이스와 계정을 생성합니다. 비밀번호는 직접 정합니다.

```bash
sudo -u postgres createuser --pwprompt muldang
sudo -u postgres createdb --owner=muldang muldang
```

## 2. 설치 파일 확인과 압축 풀기

먼저 아래 첫 명령으로 설치 파일의 SHA-256 값을 확인하고, `release.json`이나 파일을 내려받은 곳에 안내된 값과 비교합니다. 값이 다르면 파일을 사용하지 않습니다. 값이 같으면 나머지 명령을 순서대로 실행합니다.

```bash
sha256sum muldang-server-1.1.0.tar.gz
sudo useradd --system --home-dir /opt/muldang --shell /usr/sbin/nologin muldang
sudo mkdir -p /opt/muldang /etc/muldang
sudo tar xzf muldang-server-1.1.0.tar.gz -C /opt/muldang
sudo ln -sfn /opt/muldang/muldang-server-1.1.0 /opt/muldang/current
```

## 3. 데이터베이스 접속 설정

설정 파일은 제품의 버전별 폴더와 분리해 보관합니다. 새 버전으로 업데이트해도 같은 설정 파일을 사용합니다.

```bash
sudo cp /opt/muldang/current/config/application.properties.example /etc/muldang/application.properties
sudo chown root:muldang /etc/muldang/application.properties
sudo chmod 640 /etc/muldang/application.properties
sudo nano /etc/muldang/application.properties     # 데이터베이스 주소 · 계정 · 비밀번호 입력
```

## 4. 서버 실행과 상태 확인

```bash
sudo cp /opt/muldang/current/systemd/muldang-server.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now muldang-server
sudo journalctl -u muldang-server -f              # 로그의 「Started App」으로 실행 확인
curl http://127.0.0.1:4320/actuator/health        # {"status":"UP"…}
```

자바 실행 환경이나 필요한 설정이 갖춰지지 않으면 문제를 알리고 실행하지 않습니다. 데이터베이스 테이블은 처음 실행할 때 자동으로 생성합니다.

systemd를 사용하지 않으면 설치 묶음의 `bin/muldang.sh start` · `stop` · `status`로 실행, 중지, 상태 확인을 합니다. 이때 설정 파일은 `config/application.properties`를 사용하고, 로그는 `data/server.log`에 저장합니다.

## 5. 첫 관리자 등록

미리 정해진 계정이나 비밀번호는 없습니다. 처음 실행하면 서버에 설정 번호가 생성됩니다. 이 번호를 아는 사람만 첫 관리자를 등록할 수 있습니다.

아래 첫 명령은 서버에서 실행해 설정 번호를 확인합니다. 두 번째 명령은 내 컴퓨터에서 실행합니다. SSH로 접속 경로를 연 뒤, 브라우저에서 안내된 주소에 접속합니다.

```bash
sudo cat /var/lib/muldang/setup-code.txt          # bin/muldang.sh 사용 시 data/setup-code.txt 확인
ssh -L 4320:127.0.0.1:4320 <서버>                 # 내 컴퓨터에서 실행 후 http://127.0.0.1:4320 접속
```

「첫 관리자 등록」 화면에서 설정 번호, 아이디, 이름, 비밀번호를 입력해 등록합니다. 등록이 끝나면 설정 번호 파일은 자동으로 삭제됩니다. 이어서 건물과 부서를 등록하고, 「사용자 등록」에서 사용자를 등록합니다.

## 6. 사내에 열기

물당번은 기본적으로 설치한 서버 안에서만 접속할 수 있게 실행됩니다. 이 설정은 유지하고, HTTPS 연결을 처리할 웹 서버를 앞에 둡니다. 웹 서버로 nginx를 사용한다면 다음과 같이 설정합니다.

```nginx
server {
    listen 443 ssl;
    server_name plants.example.com;
    ssl_certificate     /etc/nginx/certs/plants.crt;
    ssl_certificate_key /etc/nginx/certs/plants.key;

    location / {
        proxy_pass http://127.0.0.1:4320;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
```

이어서 `/etc/muldang/application.properties`의 마지막 두 줄에서 `#`을 지워 설정을 활성화하고 물당번을 다시 실행합니다.

## 7. 데이터와 설정 백업

백업할 대상은 데이터베이스와 `/etc/muldang`입니다. 날마다 한 번 백업하고, 주기적으로 복원해 백업을 사용할 수 있는지 확인합니다.

다음 명령으로 데이터베이스를 백업합니다.

```bash
sudo -u postgres pg_dump --format=custom muldang > muldang-$(date +%F).dump
```

## 8. 새 버전으로 올리기

업데이트 전에 `CHANGELOG.md`에서 변경 사항을 확인합니다. 데이터베이스 테이블 변경은 새 버전을 처음 실행할 때 자동으로 적용됩니다.

다음 명령으로 서버를 중지하고 데이터베이스를 백업한 뒤, 새 버전으로 교체해 실행합니다.

```bash
sudo systemctl stop muldang-server
sudo -u postgres pg_dump --format=custom muldang > muldang-before-1.2.0.dump
sudo tar xzf muldang-server-1.2.0.tar.gz -C /opt/muldang
sudo ln -sfn /opt/muldang/muldang-server-1.2.0 /opt/muldang/current
sudo systemctl start muldang-server
```

로그인한 뒤 화면 맨 아래의 버전 번호를 확인합니다. 기존 작업 지시와 감사 기록이 그대로 있는지도 확인합니다.

### 이전 버전으로 복원하기

새 버전이 데이터베이스 테이블을 변경했다면 프로그램만 이전 버전으로 바꿔 실행할 수 없습니다. 물당번을 중지하고 업데이트 전 백업을 복원한 뒤 이전 버전을 실행해야 합니다. **새 버전에서 입력한 데이터는 사라집니다.**

```bash
sudo systemctl stop muldang-server
sudo -u postgres dropdb muldang && sudo -u postgres createdb --owner=muldang muldang
sudo -u postgres pg_restore --dbname=muldang muldang-before-1.2.0.dump
sudo ln -sfn /opt/muldang/muldang-server-1.1.0 /opt/muldang/current
sudo systemctl start muldang-server
```

## Docker로 실행하기

Docker를 사용하면 물당번과 PostgreSQL을 함께 실행할 수 있습니다. 설치 묶음의 압축을 푼 폴더에서 다음 명령을 실행합니다.

```bash
cp docker/env.example docker/.env                 # DB_PASSWORD와 시간대 입력
docker compose -f docker/compose.yaml up -d --build
docker compose -f docker/compose.yaml exec server cat /data/setup-code.txt
```

새 버전으로 업데이트할 때는 먼저 백업합니다. 이어서 새 설치 묶음의 압축을 풀고 기존 `docker/.env`를 옮긴 뒤, 같은 명령을 다시 실행합니다.

## 윈도 서버에서 실행하기

설정 파일을 작성한 뒤 `powershell -File bin\muldang.ps1`로 실행합니다. 컴퓨터가 켜질 때 자동으로 실행하려면 작업 스케줄러에 등록합니다.

## 지원하지 않는 기능

- LDAP나 SSO와 연동하지 않습니다. 사용자는 물당번 안에서 등록합니다.
- 여러 서버에 나누어 실행하는 구성은 지원하지 않습니다. 로그인 상태를 실행 중인 서버의 메모리에 저장하므로 서버 한 대에서만 실행합니다.
- 이메일이나 휴대폰으로 알림을 보내지 않습니다.
- 사용 기록이나 통계를 외부로 전송하지 않습니다.
