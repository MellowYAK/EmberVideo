from pathlib import Path
import math, wave, array

def install(root, flags):
    path=Path(root)/'Copper Media'
    path.mkdir(exist_ok=True)
    if 'captions' in flags:
        for lang,line in [('en','Beyond the horizon'),('ru','За горизонтом')]:
            f=path/('Opening.'+lang+'.srt')
            if not f.exists():
                f.write_text('1\n00:00:00,000 --> 00:00:03,000\n'+line+'\n\n',encoding='utf-8-sig')
    if 'music' in flags:
        for title,notes in [('Orbit',[45,52,60,64,43,50,59,62]),('Embers',[38,53,57,60,41,48,55,62])]:
            dest=path/(title+'.wav')
            if dest.exists():continue
            tmp=dest.with_suffix('.part')
            try:
                rate=24000
                with wave.open(str(tmp),'wb') as out:
                    out.setparams((1,2,rate,0,'NONE',''))
                    for i in range(32):
                        f=440*2**((notes[i%8]-69)/12)
                        bass=440*2**((notes[(i//4%2)*4]-81)/12)
                        block=array.array('h')
                        for j in range(rate//2):
                            t=j/rate
                            env=min(t*40,1,(.5-t)*10)
                            block.append(int(env*(7400*math.sin(math.tau*f*t)*math.exp(-4*t)+4100*math.sin(math.tau*bass*t)+1700*math.sin(math.tau*f*2*t))))
                        out.writeframes(block.tobytes())
                tmp.replace(dest)
            finally:tmp.unlink(missing_ok=True)
