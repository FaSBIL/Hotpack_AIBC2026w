# case-match

제조 중소기업의 기술 문제를 받아, 비슷한 사례를 해결한 지역 전문가를 추천합니다.
추천 결과는 테크노파크 담당자가 보고 고릅니다.

> `data/`의 전문가와 사례는 모두 **가상 데이터**이며 검수 전입니다.
> 지금은 어떤 글을 보내도 같은 **가짜 추천**이 나옵니다.

## 실행

Docker Desktop을 켠 뒤 저장소 폴더에서 Git Bash로 실행합니다. 지금은 `.env` 파일이 없어도 됩니다.

```bash
docker compose up --build -d
```

처음에는 패키지를 받느라 화면이 늦게 뜰 수 있습니다. `docker compose logs -f web`으로 진행 상황을 봅니다.

- 화면: http://localhost:5173
- 서버 상태: http://localhost:8000/health
- DB 연결 및 pgvector 버전: http://localhost:8000/health/db
- API 문서: http://localhost:8000/docs

`api/`와 `web/`의 코드를 고치면 바로 반영됩니다. 다른 사람이 바꾼 패키지를 받았다면 위 실행 명령을 다시 쓰고, `web` 패키지는 `docker compose restart web`도 실행합니다.

서버(`api`) 패키지는 uv로 관리합니다. 실행 중인 컨테이너에서 추가하거나 뺍니다.

```bash
docker compose exec api uv add <패키지>
docker compose exec api uv remove <패키지>
```

내 폴더의 `api/pyproject.toml`과 `api/uv.lock`이 함께 바뀝니다. 두 파일을 같이 커밋합니다.

종료:

```bash
docker compose down
```

## 로컬 DB 확인

저장소 루트에서 아래 명령으로 임시 테이블에 벡터를 저장하고 다시 읽습니다.
테스트가 끝나면 임시 테이블은 자동으로 사라집니다.

```bash
docker compose exec -T api uv run --locked python check_db.py
```

- API 컨테이너는 `db:5432`로 접속합니다. Windows에서는 `127.0.0.1:5432`를 씁니다. 포트가 겹치면 루트 `.env`에서 `DB_PORT`를 바꾸세요.
- 기본 사용자와 DB 이름은 `hotpack`입니다. 비밀번호는 `DB_PASSWORD`, 기존 `POSTGRES_PASSWORD`, 로컬 개발 전용 기본값 `hotpack-local` 순으로 적용합니다. 기본값은 외부 서비스에 쓰지 마세요.
- 새 DB의 계정 설정과 `db/init.sql`은 빈 볼륨에서 처음 실행할 때만 적용됩니다. 기존 DB는 기존 계정과 비밀번호를 유지하세요. `docker compose down`은 데이터를 보존하며 `-v`를 붙이면 볼륨까지 삭제됩니다.
- 현재 초기화 범위는 pgvector 확장입니다. 업무 테이블 생성과 CSV 적재는 별도 작업입니다.

## 폴더

지금 있는 것:

```
docker-compose.yml   api, web, db 실행 설정
.env.example         환경 변수 이름 (값은 .env에 쓰고 올리지 않음)
web/                 React (JavaScript) 담당자 화면
api/
  main.py            API 주소
  pipeline.py        MatchPipeline: 전체 순서 (지금은 가짜 추천)
  db.py              SQLAlchemy 연결
  check_db.py        벡터 저장·조회 검사
  pyproject.toml     서버 패키지 목록
  uv.lock            설치할 정확한 버전 (uv가 만들며 직접 고치지 않음)
db/init.sql          pgvector 확장 활성화
data/                가상 전문가·사례 CSV
```

## 최종 구조

`[추가 예정]`은 아직 없는 것입니다.

```
docker-compose.yml   api, web, db / [추가 예정] worker(2개)
web/                 React (JavaScript)
api/
  main.py            API 주소
  pipeline.py        MatchPipeline: 전체 순서
  guard.py           [추가 예정] InputGuard
  llm.py             [추가 예정] RequestAnalyzer, ReasonWriter
  search.py          [추가 예정] CandidateSearch
  embedders.py       [추가 예정] Embedder + BGE-M3, 상용
  rankers.py         [추가 예정] Ranker + Decision 2, 리랭커
  models.py          [추가 예정] DB 표 (SQLAlchemy)
  db.py              DB 연결
  worker.py          [추가 예정] 임베딩 작업
  pyproject.toml     서버 패키지 목록
  uv.lock            설치할 정확한 버전
db/                  init.sql, [추가 예정] load_data.py
data/                가상 전문가·사례 CSV
experiments/run.py   [추가 예정] 비교 실험
```
