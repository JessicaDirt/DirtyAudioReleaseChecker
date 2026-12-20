import json, re, subprocess, tempfile, webbrowser, sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import numpy as np
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
N = 8192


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
    return dict(db=(10*np.log10(np.maximum(power,1e-15))).round(2).tolist(),
                peak=round(peak*rate/N,1) if power[peak] else None)


def envelope(x):
    step = max(1, (len(x)+1599)//1600)
    return [[float(a.min()),float(a.max())] for a in np.array_split(x, (len(x)+step-1)//step)]


def decode(folder, fmt):
    raw = folder/'pcm'
    result = subprocess.run([ff,'-nostdin','-hide_banner','-nostats','-xerror',
        '-protocol_whitelist','file','-f',fmt,'-i',str(folder/'input'),
        '-map','0:a:0','-af','ebur128=peak=true','-f','f32le',str(raw)],
        stderr=subprocess.PIPE)
    log = result.stderr.decode(errors='replace')
    info = re.search(r'Audio: ([^,\n]+), (\d+) Hz, (mono|stereo|[12] channels), ([^,\n]+)',log.split('Output #')[0])
    if result.returncode or not info or not raw.stat().st_size:
        raise ValueError('Cannot decode. Use a valid mono or stereo WAV or FLAC.')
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
    data = dict(rate=rate,channels=channels,bits=int(bits[1]) if bits else None,
                duration=len(x)/rate, integrated=meter('I'),lra=meter('LRA'),
                tp=meter('Peak'),moments=moments,issues=sorted(issues),
                wave=envelope(x),spec=spectrum(x,rate))
    return x,data


class Handler(BaseHTTPRequestHandler):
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
        global track, temp
        if self.headers.get('Origin')!='http://'+host or self.headers.get('Host')!=host:
            return self.send_error(403)
        try:
            if self.path == '/quit':
                self.server.stopping = True
                return self.reply(True)
            n=int(self.headers['Content-Length'])
            if self.path in ('/wav','/flac'):
                track=None
                if temp:
                    temp.cleanup()
                temp=tempfile.TemporaryDirectory()
                folder=Path(temp.name)
                with open(folder/'input','wb') as out:
                    while n:
                        b=self.rfile.read(min(n,1048576))
                        if not b:
                            raise ValueError('Incomplete file')
                        out.write(b)
                        n-=len(b)
                track=decode(folder,self.path[1:])
                data=track[1]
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


if __name__=='__main__':
    track=temp=None
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:'+str(server.server_port)
        print('http://'+host,flush=True)
        if '--no-browser' not in sys.argv:
            webbrowser.open('http://'+host)
        try:
            server.stopping = False
            while not server.stopping:
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            track=None
            if temp:
                temp.cleanup()
