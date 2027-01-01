import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // 컨테이너 밖(내 브라우저)에서 접속할 수 있게 한다
    watch: { usePolling: true }, // 윈도우에서 고친 코드를 컨테이너가 알아채게 한다
    proxy: { '/v1': 'http://api:8000' }, // /v1로 시작하는 요청은 api로 넘긴다
  },
})
