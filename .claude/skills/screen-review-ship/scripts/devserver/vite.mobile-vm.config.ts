// 로컬 시험 전용 — start.sh 로 띄운다. 휴대폰 웹(/m/)을 127.0.0.1:__MOBILE__ 에. 브라우저는 포털 개발 서버의 /m/ 로 연다.
import baseFn from '__WT__/vite.mobile.config';
import { injectVmEnv } from './vmEnv.mjs';

export default (env: any) => {
    const base: any = (baseFn as any)({ ...env, mode: 'web' });
    return {
        ...base,
        base: '/m/',
        cacheDir: '__CACHE__/mobile',
        plugins: [...(base.plugins || []), injectVmEnv('/m/')],
        server: { ...base.server, host: '127.0.0.1', port: __MOBILE__, strictPort: true, proxy: undefined }
    };
};
