# KAN-2 · case-match DB 설계 v1.1

2027-01-02 · PostgreSQL 16 + pgvector · 개발 기준안. 전문가와 사례는 모두 검수 전 가상 데이터다.
정확한 자료형, 기본값, NULL 허용 여부, 키는 [생성 SQL](schema.sql)을 기준으로 한다.

## 다이어그램에서 도출한 저장 범위

| 12/31 원본 파일 끝번호 | 관찰한 동작 | 저장 규칙 |
|---|---|---|
| 172727 시퀀스 | 추가 질문 1회, 출력 검사 후 결과 저장, 등록 응답 후 사례 임베딩 | 의뢰당 질문·답변 한 쌍. 등록 시 사례와 작업을 함께 커밋한다. |
| 172743 클래스 | MatchPipeline.run / answer, 교체 가능한 Embedder와 Ranker | 같은 의뢰에 여러 실행을 허용하고 모델별 벡터와 실행 설정을 구분한다. |
| 172750 시스템 | API와 워커 2개가 PostgreSQL을 공유 | 모델·사례별 작업 1건을 두고 행 잠금으로 선점한다. |
| 172800 컴포넌트 | 필수 조건 후 약 50명, 최종 0~10명, 상위 3명 이유, 담당자 결정 | 중간 후보는 메모리에 둔다. 추천과 담당자 선택을 별도로 기록한다. |

## 관계도

```mermaid
erDiagram
    experts ||--o{ cases : owns
    cases ||--o{ embedding_jobs : queues
    embedding_models ||--o{ embedding_jobs : targets
    cases ||--o{ case_embeddings : has
    embedding_models ||--o{ case_embeddings : defines
    requests ||--o{ match_runs : runs
    embedding_models o|--o{ match_runs : uses
    match_runs ||--o{ recommendations : returns
    experts ||--o{ recommendations : appears
    recommendations ||--o{ recommendation_cases : cites
    cases ||--o{ recommendation_cases : supports
    match_runs ||--o| selections : chooses
    recommendations ||--o| selections : selected
```

## 데이터 사전

### 전문가와 해결 사례

[PlantUML 원본](KAN-2.puml) · [ERD 확대](KAN-2.svg)

두 CSV는 UTF-8 BOM을 허용하는 utf-8-sig로 읽는다. 헤더 11개씩을 같은 이름으로 매핑한다. 배열은 세미콜론으로 나누고 빈 칸은 NULL로 둔다. CSV에서 두 배열 외에는 모두 필수다. cases.updated_at은 DB가 자동 기록한다.

| experts 컬럼 | 형식 | 의미와 예 |
|---|---|---|
| expert_id | text PK | V001. 앞의 0을 유지 |
| is_virtual | boolean | 가상 여부. CSV는 모두 true |
| type | text | 개인 또는 기업 |
| field / process | text 각각 | 사출·금형 / 플라스틱 사출 |
| region / travel_regions | text / text[] | 소재지 김제 / 출장 범위 {전북 전체} |
| affiliation | text | 소속 유형. 예시 대학 |
| career_years / last_active_year | integer / smallint | 경력 15년 / 최근 활동 2026년 |
| availability | text | 즉시, 2주 이내, 1개월 이후 |

| cases 컬럼 | 형식 | 의미와 예 |
|---|---|---|
| case_id / expert_id | text PK / text FK | C0001 / V001 |
| process / problem_type | text 각각 | 플라스틱 사출 / 표면 불량 |
| materials | text[] | {PP,ABS} |
| symptom / cause | text 각각 | 리브 반대쪽 겉면이 움푹 꺼짐 / 보압 시간이 짧아 수축을 보충하지 못함 |
| action / result | text 각각 | 보압 시간을 늘리고 게이트를 키움 / 꺼짐이 눈에 띄지 않게 됨 |
| year / verification | smallint / text | 2026 / 확인됨 또는 본인 작성. 신규 기본값은 본인 작성 |

V001의 또 다른 사례 C0002는 플라스틱 사출 중 변형 문제다. 한 전문가가 두 문제를 해결해도 전문가는 한 행이다. 같은 전문가의 두 사례 모두 추천 근거가 될 수 있다.

출장 지역 공란 10건, 재료 공란 33건은 미상이다. 필수 조건이면 미상으로 통과시키지 않는다. 전북 전체는 전북 내 지역만 포함한다. 소재지와 출장지는 구별한다. 이 판정은 검색 코드에서 처리한다.

### 워커와 벡터

| 테이블 | 키와 컬럼 | 규칙 |
|---|---|---|
| embedding_models | model_key PK, dimensions | 모델명·버전·입력 조합 버전별 키. 실제 출력 차원을 양수로 등록 |
| embedding_jobs | job_id 자동 PK, case_id, model_key, status, attempts, locked_at, last_error | 사례·모델별 한 행. 상태는 queued, running, done, failed. running만 잠금 시각 필수 |
| case_embeddings | (case_id, model_key) PK, embedding vector, dimensions 자동 계산 | 모델의 차원과 일치하는 0이 아닌 벡터. 검색할 때 같은 키끼리만 비교 |

사례 등록과 대상 모델별 queued 생성은 한 트랜잭션이다. 등록 응답 후 키워드 검색에 사용할 수 있고 벡터 검색은 해당 모델 벡터가 있어야 한다. 사례 수정 시 같은 트랜잭션에서 기존 벡터를 제거하고 작업을 재대기시킨다.

워커 선점 예시. 모델별 워커라면 안쪽 WHERE에 model_key 조건을 추가한다.

```sql
WITH next_job AS (
    SELECT job_id FROM embedding_jobs
    WHERE status = 'queued'
    ORDER BY job_id LIMIT 1 FOR UPDATE SKIP LOCKED
)
UPDATE embedding_jobs j
SET status = 'running', locked_at = now(), attempts = attempts + 1
FROM next_job n WHERE j.job_id = n.job_id
RETURNING j.*;
```

선점 직후 커밋하고 외부 모델을 호출한다. 완료 시 job_id, running, 선점 당시 attempts가 일치하는 행을 잠근 후 벡터 upsert와 done 전환을 함께 커밋한다. 실패 시 failed와 오류 요약을 남긴다. 종료·재대기 시 locked_at은 NULL로 바꾼다. 재시도 시 같은 행을 queued로 되돌리고 attempts는 유지한다. 처리 중단 복구 시간과 재시도 횟수는 워커 설정에서 정한다.

### 의뢰와 결과

| 테이블 | 키와 컬럼 | 규칙 |
|---|---|---|
| requests | request_id 자동 PK, masked_text, question, masked_answer, decision, analysis JSONB, status, created_at, updated_at, notified_at | 마스킹된 내용과 분석 객체. ask는 질문만 있고 답변 대기, search는 검색, out_of_scope는 안내 종료 |
| match_runs | run_id 자동 PK, request_id, method, model_key, ranker, candidate_count, outcome, latency_ms, cost_krw, created_at | 실행 1회. 키워드 단독은 모델 키 NULL, 비용·시간 미측정은 NULL |
| recommendations | (run_id, expert_id) PK, rank_no, score, reason | 순위 1~10 중복 금지. 순위 모델의 원점수. 이유는 1~3위만 허용 |
| recommendation_cases | (run_id, expert_id, case_id) PK | 추천된 전문가 본인의 사례만 연결. API의 case_ids 배열로 조립 |
| selections | request_id PK, run_id, expert_id, selected_at | 같은 의뢰에서 실제 추천된 전문가만 1명 선택 가능. 미선택은 행 없음 |

API에서 추가 답변은 decision='ask' AND masked_answer IS NULL 조건으로 한 번만 갱신하고 변경 행 수가 1인지 확인한다. 질문과 답변은 한 쌍만 저장되지만 DB 자체가 덮어쓰기를 차단하지는 않는다. 개인정보 제거는 저장 전에 텍스트·분석 JSON·오류 모두에 적용한다. 사진 원본과 의뢰 벡터는 저장하지 않는다.

검색 완료 시 실행·추천·근거를 한 트랜잭션에 저장한다. search 의뢰만 실행하도록 서비스에서 검사한다. 결과 0명은 실행만 기록한다. 오류 시 롤백 후 별도 트랜잭션에서 failed를 기록한다. 순위 연속성, 각 추천의 근거 1건 이상, 상위 3명 이유 생성 여부는 저장 함수에서 확인한다. 현행 is_fake 응답은 실제 이력에 쓰지 않는다.

## v1.1 변경 사항

- 의뢰의 decision은 분석 결과, status는 업무 상태다. 함께 입력한다. ask는 waiting_answer, search는 processing → waiting_selection → selected 또는 processing → no_match, out_of_scope는 out_of_scope로 시작한다. 안내 완료 시 status를 notified로 바꾸고 notified_at을 함께 기록한다. 실제 통지 발송 기능은 포함하지 않는다.
- match_runs.outcome은 matched(추천 있음), no_candidates(후보 0명), no_match(후보는 있으나 적합자 없음), failed(오류) 중 하나다. candidate_count는 순위 판정 전 후보 수다. 실패한 경우에만 미측정 NULL을 허용한다.
- 사례와 의뢰의 updated_at은 수정 시 자동 갱신된다. 사례의 공정·유형·재료·증상·원인·조치·결과·연도가 바뀌면 DB 트리거가 벡터를 제거하고 이미 처리했거나 대기 중인 모델을 다시 queued로 만든다. 신규 모델의 첫 작업은 등록 로직이 생성한다. 워커는 앞서 설명한 선점 검사를 생략하면 안 된다.
- API에서 담당자에게 표시한 실행과 선택 대상을 검증한다. 실험 실행을 사용자에게 노출하지 않는 정책과 이전 실행의 선택 허용 여부는 팀 검토 대상이다. DB는 같은 의뢰·실행의 추천인지 검사한다. 상태 전이 순서, 실행 결과와 추천 행 수의 일치, 최소 근거와 이유는 서비스 검증 대상이다.

## v0.1에서 달라진 결정

기업 계정, 선발 연도, 승인·공개 절차, 배정 이후 완료 이력은 도식과 CSV에서 필수로 확인되지 않아 v1에서 제외했다. 전문가 유형 기업과 의뢰 기업 계정은 다른 개념이다. verification은 사례 출처 표시이며 관리자 승인을 의미하지 않는다. 실서비스 공개 전에는 별도 정책이 필요하다. 기존 SQL 위에 덧씌우는 마이그레이션은 제공하지 않는다.

## 검증과 적용

KAN-3 환경에서 저장소 루트의 PowerShell로 실행한다.

```powershell
docker compose up -d --build --wait db api
docker compose run --rm -T --no-deps -v "${PWD}/api:/review/api:ro" -v "${PWD}/db:/review/db:ro" -v "${PWD}/data:/review/data:ro" -w /review api uv run --project /app --locked python -B -m db.check_schema
```
 임의 이름의 스키마에서 현재 CSV와 V001·C0001·C0002·C0003 검증용 데이터를 사용하고 항상 롤백한다. 기존 공개 스키마의 업무 테이블은 변경하지 않는다.

실제 적용은 pgvector가 설치된 빈 개발 DB에서 schema.sql을 단일 트랜잭션으로 1회 실행한다. 자동 초기화에는 아직 연결하지 않았다. 추후 SQLAlchemy 매핑과 초기화 경로를 일치시킨다.
