class MatchPipeline:
    """의뢰 글을 받아 전문가 추천을 만드는 전체 순서."""

    def run(self, text):
        # 1. 입력 검사
        if not text.strip():
            raise ValueError("의뢰 글을 입력해 주세요.")

        # 2. 의뢰 분석 (추가 예정)
        # 3. 검색 (추가 예정)
        # 4. 순위 (추가 예정)
        # 5. 추천 이유 (추가 예정)

        # 지금은 어떤 글이 와도 같은 가짜 추천을 돌려준다.
        # ID는 data/의 CSV에 있는 전문가와 그 전문가의 사례다.
        return {
            "is_fake": True,
            "recommendations": [
                {
                    "expert_id": "V001",
                    "case_ids": ["C0001"],
                    "reason": "[가짜 추천] 플라스틱 제품의 겉면이 꺼지는 문제를 해결한 사례가 있습니다.",
                },
                {
                    "expert_id": "V005",
                    "case_ids": ["C0007"],
                    "reason": "[가짜 추천] 플라스틱 제품에 하얀 자국이 남는 문제를 해결한 사례가 있습니다.",
                },
            ],
        }
