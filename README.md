# case-match

제조 중소기업의 문제와 비슷한 사례를 해결한 지역 전문가를 추천합니다.

`data/`의 전문가와 사례는 모두 **가상 데이터**이며 검수 전입니다.

## Windows에서 DB 실행하기

Docker Desktop과 Python 3.11을 준비하고 저장소 루트에서 PowerShell을 엽니다.
처음 설치할 때 한 번 실행합니다. 기존 .env 파일은 유지합니다.

```powershell
if (-not (Test-Path .env)) {
    (Get-Content .env.example) -replace '^POSTGRES_PASSWORD=$', ('POSTGRES_PASSWORD=' + [guid]::NewGuid().ToString('N')) | Set-Content -Encoding ascii .env
}
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-db.txt
```

DB를 시작하고 확인합니다.

```powershell
docker compose up -d --wait db
.\.venv\Scripts\python.exe backend/check_db.py
```

`vector round trip OK`가 출력되면 임시 테이블에서 벡터 저장과 재조회가 성공한 것입니다. 확인용 테이블은 트랜잭션이 끝날 때 사라집니다.
DB를 중지할 때는 `docker compose stop db`를 사용합니다. 데이터는 Docker의 pgdata 볼륨에 남습니다.

- 로컬 Python은 127.0.0.1로 접속합니다. 포트가 겹치면 .env의 DB_PORT를 5433 등으로 바꾸고 다시 시작합니다.
- Compose에서 API와 워커를 추가할 때는 같은 네트워크에서 DB_HOST=db, DB_PORT=5432로 지정하고 POSTGRES_USER, POSTGRES_DB, POSTGRES_PASSWORD를 전달합니다.
- db/init 아래 SQL은 빈 볼륨에서 처음 시작할 때 적용됩니다. 기존 DB의 비밀번호나 스키마는 환경 설정이나 초기화 파일만 바꿔도 자동 변경되지 않습니다.
- 현재 Compose에서 실행되는 서비스는 DB입니다. 업무 테이블은 KAN-2에서 검토합니다.

## 폴더별 작업 범위

| 위치 | 함께 관리할 내용 |
|---|---|
| frontend/ | React 화면, 입력 폼, REST 클라이언트 |
| backend/app/api/ | FastAPI 경로와 요청·응답 형식 |
| backend/app/llm/ | 의뢰 분석, 추가 질문, 추천 이유, 상용 API 호출 |
| backend/app/matching/ | 후보 검색, 임베딩 어댑터, 순위 결정 |
| backend/app/workers/ | 사례 임베딩 작업 처리 |
| backend/app/db/ | API와 워커가 함께 쓰는 SQLAlchemy 연결, 모델과 저장·조회 함수 |
| db/init/ | PostgreSQL 최초 실행 SQL |
| data/ | 공유할 가상 전문가와 사례 |
| experiments/ | 평가 질문, 정답표와 비교 실험 |
| docs/ | ERD, 데이터 명세와 API 예시 |

## 변경을 합치는 방법

[팀 개발 지침](https://hotpackaibc.atlassian.net/wiki/spaces/wEY7Ok6H8ehS/pages/491548/AI)에 따라 최신 main에서 작업별 브랜치를 만들고 Jira 번호를 앞에 붙입니다. PR 제목은 브랜치명과 같게 쓰고 변경 사항과 확인 방법을 한국어로 적습니다. 팀원이 검토한 뒤 병합합니다.

여러 사람이 같은 기능에 참여하면 docs에서 입력과 출력 예시를 먼저 맞춥니다. DB 서비스 설정은 DB 담당자가, API 서비스 설정은 API 담당자가 수정합니다. compose.yaml을 동시에 수정할 때는 각자 맡은 서비스 아래만 편집하고 병합 전에 `docker compose config --quiet`로 확인합니다.
