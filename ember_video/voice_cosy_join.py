"""Short, sample-preserving ramps prevent a hard waveform splice/click."""
def repair_onset(wave,sr):
    """Conservatively interpolate an isolated early impulse.

    CosyVoice can emit an impulse around 30 ms inside a new passage. Require
    quiet context on both sides to protect sustained onsets. This heuristic
    cannot perfectly distinguish every speech transient. Keep length.
    """
    import numpy as np
    out=np.asarray(wave,dtype=np.float32).copy()
    report={'repaired':False}
    if len(out)<round(sr*.1):return out,report
    lo,hi=round(sr*.02),round(sr*.045)
    peak=lo+int(np.argmax(np.abs(out[lo:hi])))
    a,b=peak-round(sr*.006),peak+round(sr*.006)
    pre=out[max(0,a-round(sr*.012)):a]
    post=out[b+round(sr*.002):b+round(sr*.022)]
    rms=lambda x:float(np.sqrt(np.mean(x.astype(np.float64)**2)))
    amplitude=float(abs(out[peak]));context=max(rms(pre),rms(post),.00001)
    if amplitude<max(.006,4*context) or rms(pre)>amplitude/15:return out,report
    if max(abs(out[a]),abs(out[b]))>amplitude*.4:return out,report
    out[a:b+1]=np.linspace(out[a],out[b],b-a+1,dtype=np.float32)
    report.update(repaired=True,start_sample=a,end_sample=b,peak_sample=peak,peak=amplitude,context_rms=context)
    return out,report

def smooth_edges(wave,sr,milliseconds=5):
    import numpy as np
    out=np.asarray(wave,dtype=np.float32).copy()
    n=min(round(sr*milliseconds/1000),len(out)//2)
    if n:
        ramp=np.sin(np.linspace(0,np.pi/2,n,dtype=np.float32))**2
        out[:n]*=ramp;out[-n:]*=ramp[::-1]
    return out
