// 로컬 시험 전용(저장소 밖) — 직접 쓰지 말고 start.sh 로 띄운다(__WT__ 등을 채운 사본을 만든다).
// 작업 트리의 포털을 127.0.0.1:__PORTAL__ 에 띄우고 API 는 VM 게이트웨이로, /m/ 은 휴대폰 웹 개발 서버(__MOBILE__)로.
// 정적 import 여야 한다 — 동적 import 는 Vite 의 설정 번들링을 건너뛰어 vite.config.ts 의 __dirname 이 없다.
import base from '__WT__/vite.config';
import { injectVmEnv, vmProxy } from './vmEnv.mjs';

const proxy: Record<string, any> = {};
for (const key of Object.keys((base as any).server?.proxy || {})) proxy[key] = vmProxy();
proxy['/m/'] = { target: 'http://127.0.0.1:__MOBILE__', changeOrigin: false, ws: true };

export default {
    ...(base as any),
    cacheDir: '__CACHE__/portal',
    plugins: [...((base as any).plugins || []), injectVmEnv('/')],
    server: {
        ...(base as any).server,
        // node_modules 는 다른 작업 트리의 것을 링크해 쓴다 — 그 실제 경로에서 글꼴(MDI 등)을 내줄 수 있게.
        fs: { allow: ['__WT__', '__NM__'] },
        host: '127.0.0.1', port: __PORTAL__, strictPort: true, proxy
    }
};
