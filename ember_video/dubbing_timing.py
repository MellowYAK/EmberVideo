"""Deterministic speech fitting without rewriting or truncating translations."""
import math

def plan(duration,segments,lengths,min_speed_percent=105):
    slots={}
    for s in segments:
        end=s['end']
        following=[v['start'] for v in segments if v['start']>s['start'] and v['id']!=s['id']]
        end=max(end,min(following,default=duration))
        slots[s['id']]=max(.02,min(duration,end)-s['start'])
    stretch=1.0
    timings=[]
    for s in segments:
        slot=slots[s['id']]*stretch
        speech_slot=s['end']-s['start']
        target=speech_slot if lengths[s['id']]/speech_slot<=1.5 else slot
        speed=max(min_speed_percent/100,lengths[s['id']]/max(.01,target-.04))
        if not math.isfinite(speed):raise ValueError('invalid_duration')
        timings.append(dict(segment_id=s['id'],start=s['start'],slot=slot,speed=speed))
    return dict(video_stretch=stretch,duration=duration*stretch,timings=timings)

def tempo_filter(factor):
    values=[]
    while factor<.5:values.append(.5);factor/=.5
    while factor>2:values.append(2);factor/=2
    values.append(factor)
    return ','.join('atempo='+format(v,'.12g') for v in values)
