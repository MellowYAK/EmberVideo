"""Synthetic CUDA regression: graph decoding equals eager across cache overflow."""
from types import SimpleNamespace
import torch
from transformers import LlamaConfig,LlamaModel
from chatterbox.models.t3.inference.t3_hf_backend import T3HuggingfaceBackend
from voice_acceleration import install

@torch.inference_mode()
def check():
    torch.manual_seed(17)
    config=LlamaConfig(hidden_size=32,intermediate_size=64,num_hidden_layers=2,
                       num_attention_heads=4,num_key_value_heads=4,vocab_size=32)
    model=LlamaModel(config).cuda().eval()
    head=torch.nn.Linear(32,16).cuda().eval()
    token=torch.nn.Embedding(32,32).cuda()
    holder=SimpleNamespace(t3=SimpleNamespace(tfmr=model,inference=lambda:None))
    install(holder,graph=True,cache_tokens=8)
    for single in (False,True):
        model._ember_single_batch=single
        backend=T3HuggingfaceBackend(config,model,speech_enc=token,speech_head=head)
        eager_cache=graph_cache=None
        for index in range(20):
            values=torch.randn(2,3 if index==0 else 1,32,device='cuda')
            eager=model(inputs_embeds=values[:1] if single else values,past_key_values=eager_cache,use_cache=True)
            expected=head(eager.last_hidden_state[:,-1:])
            eager_cache=eager.past_key_values
            result=backend(inputs_embeds=values,past_key_values=graph_cache)
            graph_cache=result.past_key_values
            torch.testing.assert_close(result.logits[:1] if single else result.logits,expected,rtol=1e-4,atol=1e-5)
    print('graph_prefill_decode_cfg_and_overflow_passed')

if __name__=='__main__':check()
