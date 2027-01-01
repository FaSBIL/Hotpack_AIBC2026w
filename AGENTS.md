# 작업 규칙

- 작업을 시작할 때 [팀 규칙 원본](https://hotpackaibc.atlassian.net/wiki/spaces/wEY7Ok6H8ehS/pages/491548)을 읽는다. 읽을 수 없으면 사용자에게 알린다.
- 브랜치 이름은 Jira 이슈 번호로 시작한다. 예: `KAN-4-project-skeleton`
- PR 제목은 브랜치 이름과 같게, 본문은 간단한 한국어로 쓴다.
- 병합은 다른 팀원에게 요청한다. AI는 병합하지 않는다.
- 코드는 짧고 단순하게 쓴다. 지금 필요 없는 라이브러리, 기능, 빈 파일을 미리 넣지 않는다.
- 파이썬과 패키지 명령은 내 컴퓨터가 아니라 컨테이너 안에서 실행한다. 예: `docker compose exec api uv run python --version`, `docker compose exec api uv add <패키지>`
- 공개 저장소다. API 키, 토큰, 서버 주소, 개인 정보를 올리지 않는다.
- 전문가와 사례는 가상이며 검수 전이라고 화면과 문서에 표시한다.

확정된 기술: React(JavaScript), FastAPI, PostgreSQL + pgvector, SQLAlchemy
