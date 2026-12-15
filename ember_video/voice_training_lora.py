"""Small, portable adapters. Base weights are frozen, never overwritten on disk."""
import torch
from torch import nn

class Adapter(nn.Module):
    def __init__(self, base, rank=8):
        super().__init__()
        self.base=base
        self.base.requires_grad_(False)
        self.a=nn.Linear(base.in_features,rank,bias=False,device=base.weight.device)
        self.b=nn.Linear(rank,base.out_features,bias=False,device=base.weight.device)
        nn.init.normal_(self.a.weight,std=.01);nn.init.zeros_(self.b.weight)
    def forward(self,x):
        return self.base(x)+self.b(self.a(x.to(self.a.weight.dtype))).to(x.dtype)

def attach(model,names=None):
    if names is None:
        names=[n for n,m in model.named_modules() if isinstance(m,nn.Linear) and
               (n.endswith(('q_proj','v_proj','to_q','to_v')))]
    model.requires_grad_(False)
    for name in names:
        parent,_,key=name.rpartition('.')
        owner=model.get_submodule(parent) if parent else model
        old=getattr(owner,key)
        if not isinstance(old,nn.Linear):raise ValueError('training_adapter_invalid')
        setattr(owner,key,Adapter(old))
    if not names:raise ValueError('training_adapter_invalid')
    return names

def save(model,names,path):
    torch.save({'names':names,'weights':{n:p.detach().cpu() for n,p in model.named_parameters() if p.requires_grad}},path)

def merge(model,path):
    data=torch.load(path,map_location='cpu',weights_only=True)
    for name in data['names']:
        layer=model.get_submodule(name)
        delta=data['weights'][name+'.b.weight']@data['weights'][name+'.a.weight']
        if delta.shape!=layer.weight.shape:raise ValueError('training_adapter_invalid')
        with torch.no_grad():layer.weight.add_(delta.to(layer.weight))
