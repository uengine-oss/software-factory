"""Standalone browser test with private temporary inbox and local fake voice transport."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from dictation_flow import VOICE, FIXTURE, free_port, write_repos, inbox_rows, orchestrator_say
from test_question_media import picture, movie


def big():
    """지어낸 화면 — 왼쪽 위가 비어 있어 표시한 색을 셀 수 있다."""
    import io
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (900, 600), '#f4f6fb')
    d = ImageDraw.Draw(im)
    d.rectangle((60, 60, 840, 130), fill='#dfe6f5')
    for i in range(4):
        d.rectangle((60, 170+i*95, 840, 245+i*95), fill='white', outline='#cbd3e6')
    d.rectangle((640, 520, 840, 575), fill='#3566e0')
    b = io.BytesIO(); im.save(b, format='PNG')
    return b.getvalue()


def red(raw):
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(raw)).convert('RGB')
    return im.size, sum(1 for r, g, b in im.getdata() if r > 230 and g < 90 and b < 80)


def mark(page, out, w):
    """붙인 그림을 열어 동그라미 하나와 글자 하나를 남긴다."""
    page.locator('#mediaList .mk-btn').first.click()
    expect(page.locator('#attachMark')).to_be_visible()
    page.click('[id="amTool-circle"]')
    img = page.locator('.am-box').bounding_box()
    cx, cy = img['x']+img['width']*.5, img['y']+img['height']*.5
    page.mouse.move(cx-60, cy-40); page.mouse.down(); page.mouse.move(cx, cy, steps=5); page.mouse.move(cx+60, cy+40, steps=5); page.mouse.up()
    page.click('[id="amTool-text"]')
    page.mouse.click(cx-50, cy+60)
    page.locator('.am-box .rv-text').fill('여기를 왼쪽으로')
    page.keyboard.press('Enter')
    page.screenshot(path=out/f'mark-{w}.png')
    assert page.evaluate("document.documentElement.scrollWidth") <= w


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        state = tmp/'state'
        shutil.copytree(FIXTURE, state)
        port, say = free_port(), free_port()
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=str(state), VOICE_LOG_DIR=str(state/'voice'),
                   VOICE_LOCAL_ONLY='1', VOICE_HOST='127.0.0.1', VOICE_ALLOWED_LOGINS='',
                   VOICE_ENGINE='fake', VOICE_DEFAULT_MODE='dictation', VOICE_PORT=str(port),
                   VOICE_SAY_PORT=str(say), CHANGEBOARD_REPOS=str(write_repos(tmp/'repos.json')),
                   HF_HUB_OFFLINE='1', VOICE_FAKE_FAIL_IN_DICTATION='1')
        server = subprocess.Popen([str(VOICE/'bin/voice-front')], env=env)
        try:
            for _ in range(80):
                try:
                    socket.create_connection(('127.0.0.1',port),timeout=.2).close()
                    break
                except OSError:
                    time.sleep(.2)
            with sync_playwright() as p:
                browser=p.chromium.launch(args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
                page=browser.new_page(viewport={'width':1280,'height':800})
                page.on('pageerror',lambda ex: print(ex))
                page.goto(f'http://127.0.0.1:{port}/',wait_until='networkidle')
                expect(page.locator('#mediaAdd')).to_be_visible()
                page.locator('#typeInput').fill('첫 화면과 영상의 색은 어떻게 다른가요?')
                page.evaluate("""bytes => {
                  const dt=new DataTransfer();
                  dt.items.add(new File([new Uint8Array(bytes)],'paste.png',{type:'image/png'}));
                  document.querySelector('#typeInput').dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));
                }""",list(picture()))
                expect(page.locator('#mediaList img')).to_be_visible()
                page.locator('#mediaList button[aria-label$="삭제"]').click()
                expect(page.locator('#mediaTray')).to_be_hidden()
                page.locator('#mediaFiles').set_input_files([dict(name='화면.png',mimeType='image/png',buffer=picture()),
                                                          dict(name='화면 녹화.mov',mimeType='video/quicktime',buffer=movie())])
                expect(page.locator('#mediaList video')).to_be_visible()
                for w,h in [(390,844),(1280,800)]:
                    page.set_viewport_size(dict(width=w,height=h))
                    assert page.locator('#typeSend').bounding_box()['x'] < w-25
                    page.screenshot(path=out/f'attach-{w}.png')
                # 붙인 그림 위에 판서 — 취소하면 그대로, 완료하면 표시를 겹친 그림이 대신하고, 다시 열어 지울 수 있다
                page.locator('#mediaList button[aria-label="화면.png 첨부 삭제"]').click()
                page.locator('#mediaFiles').set_input_files([dict(name='시안.png',mimeType='image/png',buffer=big())])
                mark(page,out,1280)
                page.click('#amCancel')
                expect(page.locator('#mediaList .mk-btn')).to_have_text('판서')
                page.set_viewport_size(dict(width=390,height=844))
                mark(page,out,390)
                page.keyboard.press('Escape')
                expect(page.locator('#attachMark')).to_be_hidden()
                expect(page.locator('#mediaList .mk-btn')).to_have_text('판서')
                page.set_viewport_size(dict(width=1280,height=800))
                mark(page,out,1280)
                page.click('#amDone')
                expect(page.locator('#mediaList .mk-btn')).to_have_text('판서 수정')
                page.locator('#mediaList .mk-btn').click()
                page.click('#amClear'); page.click('#amDone')
                expect(page.locator('#mediaList .mk-btn')).to_have_text('판서')
                mark(page,out,1280)
                page.click('#amDone')
                page.screenshot(path=out/'marked-1280.png')
                page.click('#typeSend')
                expect(page.locator('#mediaTray')).to_be_hidden(timeout=8000)
                row=inbox_rows(state)[-1]
                shot=next(a for a in row['attachments'] if a['kind']=='image')
                size,n=red(Path(shot['path']).read_bytes())
                assert shot['marked'] and shot['name']=='시안-판서.png' and size==(900,600) and n>300, (shot,size,n)
                assert len(row['attachments'])==2 and row['text'].endswith('다른가요?')
                import json
                media=json.loads(subprocess.check_output([str(VOICE/'bin/question-media'),row['id']],env=env))
                assert media['attachments']==row['attachments']
                expect(page.locator('.line .receipt',has_text=row['id'])).to_be_visible()
                page.wait_for_selector('.app.connected',timeout=15000)
                orchestrator_say(say,'색을 확인했어요',row['id'],'이미지는 파랑이고 영상은 빨강입니다.',None,tmp)
                expect(page.get_by_text('이미지는 파랑이고 영상은 빨강입니다.',exact=False).first).to_be_visible(timeout=15000)
                page.screenshot(path=out/'answer.png')
                # 대화가 이어진 채 첨부를 보낸 뒤에도 다음 글을 보낼 수 있다
                page.set_input_files('#mediaFiles',[dict(name='시안2.png',mimeType='image/png',buffer=picture())])
                page.fill('#typeInput','이것도 봐 주세요'); page.click('#typeSend')
                expect(page.locator('#mediaTray')).to_be_hidden(timeout=8000)
                page.fill('#typeInput','첨부 없이 한 번 더'); page.click('#typeSend',timeout=5000)
                page.wait_for_timeout(800)
                assert inbox_rows(state)[-1]['heard']=='첨부 없이 한 번 더'
                browser.close()
                print('PASS paste, remove, movie, image, mark(cancel · done · reopen · clear), send, reply with ref')
        finally:
            server.terminate()
            server.wait(timeout=20)


if __name__=='__main__':
    run(Path(sys.argv[1]))
