import json, re, subprocess, tempfile, webbrowser, sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import numpy as np
import imageio_ffmpeg
import threading

ff = imageio_ffmpeg.get_ffmpeg_exe()
N = 8192


def trim_bounds(x, rate):
    first = last = None
    threshold = 10**(-50/20)
    for start in range(0, len(x), rate):
        active = np.any(abs(x[start:start+rate]) > threshold, axis=1)
        if active.any():
            if first is None:
                first = start + int(active.argmax())
            last = start + len(active) - int(active[::-1].argmax()) - 1
    if first is None:
        return None
    return dict(first=first/rate, last=last/rate,
                tail=(len(x)-last-1)/rate, end=min(len(x),last+1+rate//2)/rate)


def band_levels(power, rate):
    edges = [20, 60, 250, 500, 2000, 6000, 20000]
    bins = np.searchsorted(np.fft.rfftfreq(N, 1/rate), edges)
    totals = [power[a:b].sum() for a,b in zip(bins,bins[1:])]
    total = sum(totals)
    return [float(10*np.log10(value/total)) if value and edge < rate/2 else None
            for value,edge in zip(totals,edges)]


def track_stats(x, rate):
    channels = x.shape[1]
    sums = np.zeros(channels)
    products = np.zeros((channels, channels))
    peak = 0
    sections = []
    block_size = 10*rate
    for start in range(0, len(x), block_size):
        block = x[start:start+block_size]
        energy = 0
        for offset in range(0, len(block), rate):
            samples = block[offset:offset+rate].astype(np.float64)
            peak = max(peak, float(abs(samples).max()))
            sums += samples.sum(axis=0)
            matrix = samples.T @ samples
            products += matrix
            energy += matrix.trace()
        if len(block) == block_size:
            sections.append(dict(start=start//rate, rms=power_db(energy/block.size)))

    mean = sums/len(x)
    powers = products.diagonal()/len(x)
    correlation = balance = None
    if channels == 2:
        covariance = products/len(x) - np.outer(mean, mean)
        if min(covariance.diagonal()) > 1e-18:
            scale = np.sqrt(covariance[0,0]*covariance[1,1])
            correlation = float(np.clip(covariance[0,1]/scale, -1, 1))
        if min(powers) > 0:
            balance = power_db(powers[0]/powers[1])
    rms = power_db(powers.mean())
    return dict(correlation=correlation, balance=balance, levels=list(map(power_db,powers)),
                sections=sections, rms=rms, crest=power_db(peak**2)-rms if peak else None,
                dc=[i for i,v in enumerate(mean) if abs(v) >= .01])


def power_db(value):
    return float(10*np.log10(value)) if value > 0 else None


def spectrum(x, rate):
    size = min(N, len(x))
    win = np.hanning(size) if size > 3 else np.ones(size)
    power = np.zeros(N//2+1)
    count = 0
    for offset in range(0, len(x), 32*size):
        block = x[offset:offset+32*size]
        # Include the last partial window, aligned to the track end.
        k = len(block)//size
        if k:
            frames = block[:k*size].reshape(k, size, -1)
            fft = np.fft.rfft(frames*win[None,:,None], N, axis=1)
            power += (abs(fft)**2).mean(axis=2).sum(axis=0)
            count += k
        if len(block)%size:
            power += (abs(np.fft.rfft(x[-size:]*win[:,None], N, axis=0))**2).mean(axis=1)
            count += 1
    power *= 4/(win.sum()**2*count)
    power[[0,-1]] /= 4
    peak = int(power[1:].argmax()+1)
    return dict(bands=band_levels(power, rate), db=(10*np.log10(np.maximum(power,1e-15))).round(2).tolist(),
                peak=round(peak*rate/N,1) if power[peak] else None)


def envelope(x):
    step = max(1, (len(x)+1599)//1600)
    return [[float(a.min()),float(a.max())] for a in np.array_split(x, (len(x)+step-1)//step)]


def decode(folder, fmt):
    raw = folder/'pcm'
    result = subprocess.run([ff,'-nostdin','-hide_banner','-nostats','-xerror',
        '-protocol_whitelist','file','-f',fmt,'-i',str(folder/'input'),
        '-map','0:a:0','-af','ebur128=peak=true','-f','f32le',str(raw)],
        stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log = result.stderr.decode(errors='replace')
    info = re.search(r'Audio: ([^,\n]+), (\d+) Hz, (mono|stereo|[12] channels), ([^,\n]+)',log.split('Output #')[0])
    if result.returncode or not info or not raw.stat().st_size:
        raise ValueError('Cannot decode. Use a valid mono or stereo WAV, FLAC or MP3.')
    codec, rate, layout, sample = info.groups()
    rate = int(rate)
    channels = 1 if layout in ('mono','1 channels') else 2
    bits = re.search(r'(\d+) bit',sample) or re.search(r'pcm_[suf](\d+)',codec) or re.search(r's(\d+)',sample)
    x = np.memmap(raw,dtype='<f4',mode='r').reshape(-1,channels)
    summary = log.rsplit('Summary:',1)[-1]
    def meter(key):
        return re.search(key+r':\s+([\d.\-inf]+)',summary)[1]
    moments, issues = [], []
    for t,m,p in re.findall(r't:\s*([\d.e+-]+).*? M:\s*([-\d.infa]+).*?FTPK:\s*(.*?) dBFS',log):
        moments.append([float(t),max(-100,float(m))])
        if max(map(float,p.split())) > 0:
            issues.append([max(0,float(t)-.1),float(t),'True peak > 0 dBTP'])
    quiet = None
    hop = max(1,rate//10)
    for i in range(0,len(x),hop):
        a = abs(x[i:i+hop])
        if not np.isfinite(a).all():
            raise ValueError('Invalid PCM samples')
        if a.max() <= .0001:
            if quiet is None:
                quiet = i
        elif quiet is not None:
            if i-quiet >= rate*.2:
                issues.append([quiet/rate,i/rate,'Silence'])
            quiet = None
        if (a>=.99996).any():
            issues.append([i/rate,min(i+hop,len(x))/rate,'Near full scale'])
    if quiet is not None and (len(x)-quiet >= rate*.2 or quiet==0):
        issues.append([quiet/rate,len(x)/rate,'Silence'])
    lossy = fmt == 'mp3' or codec.startswith(('mp3','mp2','aac','adpcm','wmav'))
    data = dict(rate=rate,channels=channels,lossy=lossy,bits=int(bits[1]) if bits and not lossy else None,
                duration=len(x)/rate, integrated=meter('I'),lra=meter('LRA'),
                tp=meter('Peak'),moments=moments,issues=sorted(issues),
                trim=trim_bounds(x,rate), stats=track_stats(x,rate),
                wave=envelope(x),spec=spectrum(x,rate))
    return x,data


# Optional Linux desktop output. Feed the existing float PCM straight to
# PulseAudio / PipeWire, without routing playback through the embedded browser.
class LinuxOutput:
    def __init__(self):
        self.devices = {}
        self.process = None
        self.position = 0
        self.error = None

    def outputs(self):
        import shutil
        if not (shutil.which('pacat') and shutil.which('pactl')):
            return {}
        try:
            raw = subprocess.check_output(['pactl','-f','json','list','sinks'], timeout=2)
            self.devices = {s['name']:s['description'] for s in json.loads(raw)}
        except (OSError, subprocess.SubprocessError, ValueError, KeyError):
            return {}
        return self.devices

    def stop(self):
        proc = self.process
        self.process = None
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            self.worker.join()

    def control(self, action, slot, opts):
        if action == 'pause':
            self.stop()
        elif action in ('play','adjust'):
            samples, info = tracks[slot]
            volume = min(1., max(0., float(opts['volume'])))
            self.settings = (samples, volume, bool(opts['mono']))
            if action == 'play' or (self.process and self.rate != info['rate']):
                self.stop()
                self.error = None
                self.rate = info['rate']
                start = float(opts['start']) if action == 'play' else self.position
                self.position = max(0, start)
                self.end = min(float(opts['end']), *(d['duration'] for x,d in tracks.values()))
                device = opts['device']
                if device not in self.devices and device != '@DEFAULT_SINK@':
                    raise ValueError('Choose an available audio output.')
                self.process = subprocess.Popen([
                    'pacat','--playback','--raw','--format=float32le','--channels=2',
                    '--rate='+str(self.rate),'--device='+device,'--latency-msec=40',
                    '--client-name=Dirty Audio Release Checker','--stream-name=Audition'
                ], stdin=subprocess.PIPE, bufsize=0)
                self.worker = threading.Thread(target=self.stream, args=(self.process,), daemon=True)
                self.worker.start()
        return dict(position=self.position, playing=self.process is not None and self.worker.is_alive(),
                    error=self.error)

    def stream(self, proc):
        rate = self.rate
        cursor, end = round(self.position*rate), round(self.end*rate)
        previous = self.settings[0]
        def stereo(x):
            return np.broadcast_to(x[cursor:limit], (limit-cursor, 2))
        try:
            with proc.stdin as pipe:
                while self.process is proc and cursor < end:
                    limit = min(end, cursor+round(rate*.012))
                    samples, volume, mono = self.settings
                    block = stereo(samples)
                    if samples is not previous:
                        fade = np.linspace(0,1,len(block),dtype='f4')[:,None]
                        block = stereo(previous)*(1-fade) + block*fade
                        previous = samples
                    if mono:
                        block = np.broadcast_to(block.mean(axis=1,keepdims=True),block.shape)
                    data = memoryview((block*volume).astype('<f4',copy=False).tobytes())
                    while data:
                        data = data[pipe.write(data):]
                    cursor = limit
                    self.position = max(self.position, cursor/rate-.06)
            if proc.wait() and self.process is proc:
                raise BrokenPipeError
            if self.process is proc:
                self.position = self.end
        except (OSError, ValueError):
            if self.process is proc:
                self.error = 'Output unavailable. Choose another device or Web audio.'
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        if sys.stderr is not None:
            super().log_message(*args)

    def reply(self, body, status=200, mime='application/json'):
        if mime=='application/json':
            body=json.dumps(body,allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src blob:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path!='/' or self.headers.get('Host')!=host:
            return self.send_error(404)
        self.reply(Path(__file__).with_name('index.html').read_bytes(),200,'text/html; charset=utf-8')

    def do_POST(self):
        if self.headers.get('Origin')!='http://'+host or self.headers.get('Host')!=host:
            return self.send_error(403)
        try:
            if self.path == '/quit':
                self.server.stopped.set()
                return self.reply(True)
            n=int(self.headers['Content-Length'])
            slot = self.headers.get('X-Track', 'A')
            if slot not in ('A', 'B'):
                return self.send_error(400)
            if self.path == '/outputs':
                return self.reply(output.outputs() if output else {})
            if output and self.path in ('/play','/pause','/adjust','/progress') and 0 < n <= 1024:
                return self.reply(output.control(self.path[1:],slot,json.loads(self.rfile.read(n))))
            track = tracks.get(slot)
            if self.path == '/clear':
                track = None
                release(slot)
                return self.reply(True)
            if self.path == '/pcm' and track and 0 < n <= 16:
                start = int(self.rfile.read(n))
                samples, info = track
                if not 0 <= start < len(samples):
                    return self.send_error(416)
                chunk = samples[start:start + info['rate']]
                return self.reply(chunk.tobytes(), mime='application/octet-stream')
            if self.path in ('/wav','/flac','/mp3'):
                with tempfile.TemporaryDirectory(dir=storage.name) as staging:
                    folder = Path(staging)
                    with open(folder/'input','wb') as out:
                        while n:
                            chunk = self.rfile.read(min(n,1048576))
                            if not chunk:
                                raise ValueError('Incomplete file')
                            out.write(chunk)
                            n -= len(chunk)
                    samples, data = decode(folder,self.path[1:])
                    # Close the mapping before moving the file on Windows.
                    del samples
                    track = None
                    release(slot)
                    destination = Path(storage.name)/slot
                    (folder/'pcm').replace(destination)
                    tracks[slot] = (np.memmap(destination, dtype='<f4', mode='r')
                                    .reshape(-1,data['channels']), data)
            elif self.path in ('/wave','/spec') and track and n<200:
                x,d=track
                a,b=json.loads(self.rfile.read(n))
                r=d['rate']
                region=x[max(0,round(a*r)):round(b*r)]
                data=envelope(region) if self.path=='/wave' else spectrum(region,r)
            else:
                raise ValueError('Reload the audio file')
            self.reply(data)
        except ConnectionError:
            return
        except Exception as e:
            self.reply(str(e) if isinstance(e,ValueError) else 'Analysis failed. Check file and temporary disk space.',400)


def release(slot):
    if output: output.stop()
    tracks.pop(slot, None)
    (Path(storage.name)/slot).unlink(missing_ok=True)


if __name__=='__main__':
    tracks = {}
    output = LinuxOutput() if sys.platform == 'linux' and not {'--browser','--no-browser'}.intersection(sys.argv) else None
    storage = tempfile.TemporaryDirectory()
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:'+str(server.server_port)
        print('http://'+host,flush=True)
        server.stopped = threading.Event()
        server.timeout = .2

        def serve():
            while not server.stopped.is_set():
                server.handle_request()

        try:
            if '--no-browser' in sys.argv or '--browser' in sys.argv:
                if '--browser' in sys.argv:
                    webbrowser.open('http://'+host)
                serve()
            else:
                import desktop
                worker = threading.Thread(target=serve)
                worker.start()
                try:
                    desktop.show('http://'+host, server.stopped)
                finally:
                    server.stopped.set()
                    worker.join()
        except KeyboardInterrupt:
            pass
        finally:
            if output: output.stop()
            tracks.clear()
            storage.cleanup()
