"""Optional end-to-end test. Requires Playwright and Chrome."""
import hashlib, tempfile, subprocess, sys, wave
from pathlib import Path
import numpy as np
from playwright.sync_api import sync_playwright, expect
from app import ff

def test(folder):
    rate=48000
    t=np.arange(rate*3)/rate
    tones=np.concatenate([np.sin(2*np.pi*f*t) for f in (440,1760)])
    def write(name,s):
        with wave.open(str(folder/name),'wb') as w:
            w.setparams((1 if s.ndim==1 else 2,2,rate,0,'NONE','NONE'))
            w.writeframes((s*16000).astype('<i2').tobytes())
    write('tones.wav',tones)
    write('phase.wav',np.column_stack((tones,-tones)))
    write('silent.wav',tones*0)
    write('hot.wav',np.clip(tones*3,-2.048,2.04794))
    subprocess.run([ff,'-loglevel','error','-i',str(folder/'phase.wav'),str(folder/'phase.flac')],check=True)
    (folder/'bad.wav').write_bytes(b'bad')
    def hashes():
        return {p:hashlib.sha256(p.read_bytes()).digest() for p in folder.iterdir()}
    before=hashes()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--no-sandbox'])
        p=browser.new_page()
        def wait(expr):
            for _ in range(100):
                if p.evaluate(expr):
                    return
                p.wait_for_timeout(60)
            raise AssertionError(expr)
        errors=[]
        p.on('pageerror',lambda e:print(e,flush=True))
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(server.stdout.readline().strip())
        def load(name):
            p.locator('#file').set_input_files(str(folder/name))
            expect(p.locator('#state')).to_contain_text(name+' ·',timeout=15000)
            print(name,p.locator('#meters').inner_text().splitlines(),flush=True)
        dt=p.evaluate_handle("""bytes=>{let dt=new DataTransfer();dt.items.add(new File([new Uint8Array(bytes)],'tones.wav'));return dt}""",list((folder/'tones.wav').read_bytes()))
        p.dispatch_event('body','drop',{'dataTransfer':dt})
        expect(p.locator('#meters')).to_contain_text('1 mono')
        def select(a,b,hz):
            box=p.locator('#wave').bounding_box()
            def move(u):
                p.mouse.move(box['x']+48+u*(box['width']-80),box['y']+65,steps=5)
            move(a);p.mouse.down();move(b);p.mouse.up()
            import re
            expect(p.locator('#part')).to_have_text(re.compile('Selection peak .*Hz'))
            label=p.locator('#part').inner_text()
            print(label)
            assert abs(float(label.split()[-2])-hz)<4
        select(.05,.45,440)
        select(.55,.95,1760)
        p.click('#zoom')
        wait('view[0]>3')
        p.check('#mono')
        p.click('#play')
        wait('audio.currentTime>3.5')
        wait('audio.paused')
        assert abs(p.eval_on_selector('audio','a=>a.currentTime')-5.7)<.15
        load('phase.flac')
        expect(p.locator('#meters')).to_contain_text('2 stereo')
        select(.05,.45,440)
        select(.55,.95,1760)
        load('silent.wav')
        expect(p.locator('#full')).to_contain_text('silence')
        expect(p.locator('#issues')).to_contain_text('Silence')
        load('hot.wav')
        expect(p.locator('#issues')).to_contain_text('Near full scale')
        expect(p.locator('#issues')).to_contain_text('True peak')
        p.select_option('#issues',index=1)
        expect(p.locator('#part')).to_contain_text('Hz')
        p.locator('#file').set_input_files(str(folder/'bad.wav'))
        expect(p.locator('#state')).to_contain_text('Cannot decode')
        load('tones.wav')
        assert not errors,errors
        browser.close()
    assert before==hashes()
    print('PASS, all source hashes unchanged')

server=subprocess.Popen([sys.executable,str(Path(__file__).with_name('app.py')),'--no-browser'],stdout=subprocess.PIPE,text=True)
try:
    with tempfile.TemporaryDirectory() as folder:
        test(Path(folder))
finally:
    if sys.platform=='win32':
        server.terminate()
    else:
        import signal
        server.send_signal(signal.SIGINT)
    server.wait()
