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
    write('short.wav',tones[:rate//4])
    long_tone = np.sin(2*np.pi*110*np.arange(rate*10)/rate)
    song = np.concatenate([long_tone*.25,long_tone,np.zeros(rate*2)])
    write('sections.wav',np.column_stack((song,song*.98)))
    write('master.wav',np.column_stack((song[:-rate],song[:-rate]))*1.5)
    write('phase.wav',np.column_stack((tones,-tones)))
    write('silent.wav',tones*0)
    write('hot.wav',np.clip(tones*3,-2.048,2.04794))
    subprocess.run([ff,'-loglevel','error','-i',str(folder/'phase.wav'),str(folder/'phase.flac')],check=True)
    subprocess.run([ff,'-loglevel','error','-i',str(folder/'tones.wav'),str(folder/'preview.mp3')],check=True)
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
        p.add_init_script('''const originalConnect=GainNode.prototype.connect;
        GainNode.prototype.connect=function(target,...args){
          if(target===this.context.destination){
            window.meter=this.context.createAnalyser()
            originalConnect.call(this,window.meter)
          }
          return originalConnect.call(this,target,...args)
        }
        window.measuredPeak=()=>{
          const bins=new Float32Array(meter.frequencyBinCount)
          meter.getFloatFrequencyData(bins)
          return bins.indexOf(Math.max(...bins))*meter.context.sampleRate/meter.fftSize
        }''')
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
        assert abs(p.evaluate('audio.currentTime')-5.7)<.15
        load('phase.flac')
        expect(p.locator('#stereo')).to_contain_text('Possible phase trouble')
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
        expect(p.locator('#stereo')).to_have_text('Mono file')
        expect(p.locator('#meters')).to_contain_text('-8.4 LUFS')
        expect(p.locator('#meters')).to_contain_text('-6.2 dBTP')
        expect(p.locator('#meters')).to_contain_text('2.3 LU')
        load('short.wav')
        expect(p.locator('#blocks')).to_contain_text('needs two')
        load('sections.wav')
        expect(p.locator('#issues')).to_contain_text('Silence')
        expect(p.locator('#trim')).to_contain_text('0:20.5')
        expect(p.locator('#edges')).to_contain_text('Tail 2.00 s')
        expect(p.locator('#stereo')).to_contain_text('Very mono · Balanced')
        expect(p.locator('#leader')).to_contain_text('Bass leads')
        p.get_by_role('button',name='Loudest',exact=False).click()
        expect(p.locator('#range')).to_contain_text('10.000 – 20.000')
        p.get_by_role('button',name='Quietest',exact=False).click()
        expect(p.locator('#range')).to_contain_text('0.000 – 10.000')
        p.click('#pin')
        load('master.wav')
        expect(p.locator('#difference')).to_contain_text('Tail 1.0 s shorter')
        print(p.locator('#difference').inner_text())
        load('preview.mp3')
        expect(p.locator('#lossy')).to_be_visible()
        select(.05,.45,440)
        p.click('#pin')
        load('tones.wav')
        expect(p.locator('#lossy')).to_be_hidden()
        expect(p.locator('#difference')).to_contain_text('Lossy source')
        p.locator('#second').set_input_files(str(folder/'sections.wav'))
        expect(p.locator('#songB')).to_contain_text('sections.wav')
        p.uncheck('#mono')
        p.locator('#toggle').click(delay=150)
        wait('audio.currentTime>1.1')
        wait('Math.abs(measuredPeak()-440)<25')
        before_switch=p.evaluate('audio.currentTime')
        p.keyboard.press('Space')
        expect(p.locator('#songB')).to_have_attribute('aria-pressed','true')
        assert before_switch<=p.evaluate('audio.currentTime')<before_switch+.5
        wait('Math.abs(measuredPeak()-110)<25')
        p.keyboard.press('Space')
        wait('Math.abs(measuredPeak()-440)<25')
        p.locator('#toggle').click(delay=150)
        paused=p.evaluate('audio.currentTime')
        wait("meter.context.state==='closed'")
        p.wait_for_timeout(300)
        assert p.evaluate('audio.currentTime')==paused
        p.keyboard.press('Space')
        assert p.evaluate('audio.paused') and p.evaluate('audio.currentTime')==paused
        expect(p.locator('#leader')).to_contain_text('Bass leads')
        p.locator('#toggle').click(delay=150)
        wait('audio.currentTime>'+str(paused+.2))
        wait('Math.abs(measuredPeak()-110)<25')
        p.evaluate('audio.currentTime=0.2')
        wait('audio.currentTime>.45 && Math.abs(measuredPeak()-110)<25')
        p.locator('#toggle').click(delay=150)
        wait("meter.context.state==='closed'")
        p.click('#removeB')
        expect(p.locator('#ab')).to_be_hidden()
        p.locator('#file').set_input_files([str(folder/'phase.flac'),str(folder/'preview.mp3')])
        expect(p.locator('#songB')).to_contain_text('preview.mp3')
        p.keyboard.press('Space')
        expect(p.locator('#lossy')).to_be_visible()
        select(.55,.95,1760)
        print('PASS: A/B signal, timing, pause, pair load and selection')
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
