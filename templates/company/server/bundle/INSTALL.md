# 물당번 기업용 설치와 버전 올리기

리눅스 서버 한 대와 PostgreSQL 을 기준으로 적었습니다. 명령의 `1.1.0` 은 받은 버전으로 바꿉니다.

## 1. 준비

| 무엇 | 버전 |
|---|---|
| 자바(JRE 또는 JDK) | 17 이상. 오래 쓸 서버에는 21 이나 25 를 권합니다 |
| PostgreSQL | 15 이상. 물당번만 쓸 데이터베이스와 계정 |
| 리눅스 | 메모리 1GB 이상. systemd 가 있으면 켜질 때 함께 켤 수 있습니다 |

오늘과 기한은 서버의 시계로 셉니다. 시간대가 다르면 먼저 맞춥니다.

```bash
sudo timedatectl set-timezone Asia/Seoul
```

데이터베이스와 계정을 만듭니다. 비밀번호는 직접 정합니다.

```bash
sudo -u postgres createuser --pwprompt muldang
sudo -u postgres createdb --owner=muldang muldang
```

## 2. 풀기

`release.json` 이나 내려받은 곳에 적힌 SHA-256 과 같은지 먼저 봅니다. 다르면 쓰지 않습니다.

```bash
sha256sum muldang-server-1.1.0.tar.gz
sudo useradd --system --home-dir /opt/muldang --shell /usr/sbin/nologin muldang
sudo mkdir -p /opt/muldang /etc/muldang
sudo tar xzf muldang-server-1.1.0.tar.gz -C /opt/muldang
sudo ln -sfn /opt/muldang/muldang-server-1.1.0 /opt/muldang/current
```

## 3. 설정

설정은 버전과 따로 둡니다. 새 버전으로 올려도 그대로 씁니다.

```bash
sudo cp /opt/muldang/current/config/application.properties.example /etc/muldang/application.properties
sudo chown root:muldang /etc/muldang/application.properties
sudo chmod 640 /etc/muldang/application.properties
sudo nano /etc/muldang/application.properties     # 데이터베이스 주소 · 계정 · 비밀번호
```

## 4. 켜기

```bash
sudo cp /opt/muldang/current/systemd/muldang-server.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now muldang-server
sudo journalctl -u muldang-server -f              # 기록 보기. 「Started App」이 나오면 켜진 것입니다
curl http://127.0.0.1:4320/actuator/health        # {"status":"UP"…}
```

자바나 설정이 모자라면 무엇이 모자라는지 알리고 켜지지 않습니다. 테이블은 처음 켤 때 저절로 만듭니다.

systemd 를 쓰지 않으면 묶음의 `bin/muldang.sh start` · `stop` · `status` 로 켜고 끕니다. 설정은 `config/application.properties`, 기록은 `data/server.log` 를 씁니다.

## 5. 첫 관리자 만들기

미리 정해진 계정도 비밀번호도 없습니다. 처음 켜면 서버에 설정 번호가 생기고, 그 번호를 아는 사람만 첫 관리자를 정합니다.

```bash
sudo cat /var/lib/muldang/setup-code.txt          # bin/muldang.sh 로 켰으면 data/setup-code.txt
ssh -L 4320:127.0.0.1:4320 <서버>                 # 내 컴퓨터에서. 그다음 http://127.0.0.1:4320 을 엽니다
```

번호 · 아이디 · 이름 · 비밀번호를 적으면 끝입니다. 번호 파일은 저절로 지워집니다. 이어서 건물과 부서를 만들고, 사용자를 더합니다.

## 6. 사내에 열기

물당번은 이 서버 안에서만 들어올 수 있게 켜집니다. 그대로 두고 앞에 HTTPS 를 맡는 웹 서버를 둡니다. nginx 라면 이렇게 적습니다.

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

그리고 `/etc/muldang/application.properties` 의 마지막 두 줄에서 `#` 을 지우고 다시 켭니다.

## 7. 백업

지킬 것은 데이터베이스와 `/etc/muldang` 입니다. 날마다 한 번 백업하고, 가끔 되살려 봅니다.

```bash
sudo -u postgres pg_dump --format=custom muldang > muldang-$(date +%F).dump
```

## 8. 새 버전으로 올리기

바뀐 점(`CHANGELOG.md`)을 먼저 읽습니다. 테이블을 바꾸는 일은 새 버전이 처음 켜질 때 저절로 합니다.

```bash
sudo systemctl stop muldang-server
sudo -u postgres pg_dump --format=custom muldang > muldang-before-1.2.0.dump
sudo tar xzf muldang-server-1.2.0.tar.gz -C /opt/muldang
sudo ln -sfn /opt/muldang/muldang-server-1.2.0 /opt/muldang/current
sudo systemctl start muldang-server
```

로그인해서 맨 아래의 버전 번호와 작업 지시 · 감사 기록이 그대로인지 봅니다.

**되돌리기.** 새 버전이 테이블을 바꿨으면 옛 버전만 다시 켤 수 없습니다. 물당번을 멈추고 백업을 되살린 뒤 옛 버전으로 돌립니다. 새 버전에서 적은 것은 사라집니다.

```bash
sudo systemctl stop muldang-server
sudo -u postgres dropdb muldang && sudo -u postgres createdb --owner=muldang muldang
sudo -u postgres pg_restore --dbname=muldang muldang-before-1.2.0.dump
sudo ln -sfn /opt/muldang/muldang-server-1.1.0 /opt/muldang/current
sudo systemctl start muldang-server
```

## Docker 로 켜기

PostgreSQL 까지 함께 켭니다. 묶음을 푼 폴더에서 부릅니다.

```bash
cp docker/env.example docker/.env                 # DB_PASSWORD 와 시간대를 적습니다
docker compose -f docker/compose.yaml up -d --build
docker compose -f docker/compose.yaml exec server cat /data/setup-code.txt
```

새 버전으로 올릴 때는 백업한 뒤 새 묶음을 풀고, `docker/.env` 를 옮겨 같은 명령을 다시 부릅니다.

## 윈도 서버

설정을 적고 `powershell -File bin\muldang.ps1` 로 켭니다. 컴퓨터가 켜질 때 함께 켜려면 작업 스케줄러에 등록합니다.

## 하지 못하는 것

- 사내 계정(LDAP · SSO)과 잇지 않습니다. 사용자는 물당번 안에서 만듭니다.
- 여러 대로 나누어 켜지 않습니다. 로그인이 그 서버의 메모리에 있으므로 한 대만 켭니다.
- 메일이나 휴대폰으로 알리지 않습니다.
- 쓰는 모습이나 통계를 바깥으로 보내지 않습니다.
