// 튜토리얼 VM 설치본의 index.html 에 컨테이너 시작 스크립트가 넣은 window._env_ 블록을 그대로 가져와 개발 서버 HTML 에 넣는다.
// VM_GATEWAY: VM 게이트웨이 주소(<YOUR_TUTORIAL_VM>). VM_HOST_HEADER: 게이트웨이에 보낼 Host(기본 VM_GATEWAY 의 host:port).
const VM = process.env.VM_GATEWAY;
if (!VM) throw new Error('VM_GATEWAY 가 비어 있다 — 튜토리얼 VM 게이트웨이 주소(<YOUR_TUTORIAL_VM>)를 준다');
const HOST = process.env.VM_HOST_HEADER || new URL(VM).host;

export async function vmEnvScript(path = '/') {
    const html = await (await fetch(`${VM}${path}`)).text();
    const m = html.match(/<script>\s*window\._env_ = \{[\s\S]*?<\/script>/);
    if (!m) throw new Error(`VM ${path} 에 window._env_ 블록이 없다`);
    return m[0];
}

export function injectVmEnv(path = '/') {
    let cached = null;
    return {
        name: 'inject-vm-env',
        async transformIndexHtml(html) {
            cached = cached || (await vmEnvScript(path));
            return html.replace(/<head>/i, `<head>\n${cached}`);
        }
    };
}

/** 게이트웨이로 보내는 프록시 한 칸. Host 를 VM 이 쓰는 값(VM_HOST_HEADER)으로 맞춘다(테넌트 = Host 첫 라벨인 게이트웨이). */
export function vmProxy() {
    return {
        target: VM,
        changeOrigin: false,
        ws: true,
        proxyTimeout: 0,
        timeout: 0,
        configure: (proxy) => {
            proxy.on('proxyReq', (req) => req.setHeader('host', HOST));
        }
    };
}
