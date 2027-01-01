import { useState } from 'react'

export default function App() {
  const [text, setText] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault() // 폼을 보낼 때 페이지가 새로고침되는 것을 막는다
    setResult(null)
    setError('')
    setLoading(true)
    try {
      const response = await fetch('/v1/requests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      })
      if (response.status === 400) {
        setError((await response.json()).detail) // 서버가 알려 준 입력 오류
      } else if (!response.ok) {
        setError('서버에서 오류가 났습니다.')
      } else {
        setResult(await response.json())
      }
    } catch {
      setError('서버에 연결할 수 없습니다.')
    }
    setLoading(false)
  }

  return (
    <main>
      <h1>case-match 담당자 화면</h1>
      <p>테크노파크 담당자가 추천 결과를 보고 전문가를 고르는 화면입니다.</p>
      <p className="notice">전문가와 사례는 모두 가상 데이터이며 검수 전입니다.</p>

      <form onSubmit={handleSubmit}>
        <label htmlFor="text">의뢰 글</label>
        <textarea
          id="text"
          rows="6"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <button disabled={loading}>{loading ? '보내는 중' : '보내기'}</button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}

      {result && (
        <section>
          <h2>추천 결과</h2>
          {result.is_fake && (
            <p className="notice">입력 내용과 상관없이 항상 같은 가짜 추천입니다.</p>
          )}
          <ol>
            {result.recommendations.map((item) => (
              <li key={item.expert_id}>
                <strong>전문가 {item.expert_id}</strong> (근거 사례: {item.case_ids.join(', ')})
                <p>{item.reason}</p>
              </li>
            ))}
          </ol>
        </section>
      )}
    </main>
  )
}
