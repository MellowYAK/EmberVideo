"""Bounded sequential source-video frames; source audio is intentionally excluded."""
class ClipReader:
    def __init__(self,path,start=0,loop=False,end=None,speed=1):
        import av
        self.container=av.open(str(path));self.stream=self.container.streams.video[0]
        self.duration=float(self.stream.duration*self.stream.time_base) if self.stream.duration else self.container.duration/1e6
        self.duration=min(self.duration,end) if end is not None else self.duration
        self.start=start;self.speed=speed;self.loop=loop;self.last=-1
        if not 0<=start<self.duration or not .5<=speed<=2:
            self.container.close();raise ValueError("clip_range")
        self.reset()

    def reset(self):
        self.container.seek(0,stream=self.stream)
        self.frames=iter(self.container.decode(self.stream))
        self.current=next(self.frames);self.future=next(self.frames,None)

    def image(self,elapsed):
        elapsed*=self.speed
        span=self.duration-self.start
        target=self.start+(elapsed%span if self.loop else min(elapsed,span))
        if target<self.last:self.reset()
        while self.future is not None and float(self.future.time or 0)<=target:
            self.current=self.future;self.future=next(self.frames,None)
        self.last=target
        return self.current.to_image().convert('RGB')

    def close(self):self.container.close()
