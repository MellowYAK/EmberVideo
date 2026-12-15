"""Bounded CUDA graph adapter for the installed multilingual Chatterbox v3.

The upstream sampling loop and full precision audio decoder remain unchanged.
"""
def install(model, graph=False, cache_tokens=512):
    import torch
    from chatterbox.models.t3.inference.t3_hf_backend import T3HuggingfaceBackend
    from transformers.modeling_outputs import CausalLMOutputWithCrossAttentions
    from transformers import StaticCache, DynamicCache
    if getattr(model.t3, '_ember_acceleration', False):
        return
    original = model.t3.inference
    def inference(*args, **kwargs):
        model.t3.tfmr._ember_single_batch = kwargs.get('cfg_weight', .5) == 0
        kwargs['t3_cond'].to(device=model.device, dtype=next(model.t3.parameters()).dtype)
        try:
            return original(*args, **kwargs)
        finally:
            model.t3.patched_model = None
    model.t3.inference = inference
    model.t3._ember_acceleration = True
    warmup_stream = [None]
    @torch.inference_mode()
    def forward(self, inputs_embeds, past_key_values=None, use_cache=True,
                output_attentions=False, output_hidden_states=True, return_dict=True):
        single = getattr(self.model, '_ember_single_batch', False)
        if graph and ((past_key_values is None and inputs_embeds.shape[1] < cache_tokens) or hasattr(self, '_cache')):
            if past_key_values is not None and self._position >= cache_tokens:
                past_key_values = DynamicCache(ddp_cache_data=[(layer.keys[:,:,:self._position].clone(),layer.values[:,:,:self._position].clone()) for layer in self._cache.layers])
                del self._cache
                self._graph = None
                return forward(self, inputs_embeds, past_key_values, use_cache)
            values = inputs_embeds[:1] if single else inputs_embeds
            if past_key_values is None:
                self._position = values.shape[1]
                self._cache = StaticCache(config=self.model.config, max_cache_len=cache_tokens)
                output = self.model(inputs_embeds=values, past_key_values=self._cache,
                                    use_cache=True, output_hidden_states=False, return_dict=True)
                self._graph = None
                hidden = output.last_hidden_state[:, -1:, :]
            else:
                if self._graph is None:
                    self._input = values.clone()
                    self._pos = torch.tensor([self._position], device=values.device)
                    self._mask = torch.zeros((1,1,1,cache_tokens),device=values.device,dtype=values.dtype)
                    self._mask[:,:,:,self._position+1:] = torch.finfo(values.dtype).min
                    def step():
                        return self.model(inputs_embeds=self._input, past_key_values=self._cache,
                                          cache_position=self._pos, position_ids=self._pos.unsqueeze(0),
                                          attention_mask=self._mask, use_cache=True,
                                          output_hidden_states=False, return_dict=True).last_hidden_state
                    if warmup_stream[0] is None:warmup_stream[0]=torch.cuda.Stream()
                    side=warmup_stream[0];side.wait_stream(torch.cuda.current_stream())
                    with torch.cuda.stream(side):
                        for _ in range(3):step()
                    torch.cuda.current_stream().wait_stream(side)
                    self._graph=torch.cuda.CUDAGraph()
                    with torch.cuda.graph(self._graph):self._hidden=step()
                self._input.copy_(values)
                self._pos.fill_(self._position)
                self._mask[:,:,:,:self._position+1]=0
                self._graph.replay()
                hidden=self._hidden
                self._position+=1
            logits=self.speech_head(hidden)
            if single:logits=logits.expand(2,-1,-1)
            return CausalLMOutputWithCrossAttentions(logits=logits,past_key_values=self._cache)
        output = self.model(inputs_embeds=inputs_embeds[:1] if single else inputs_embeds,
                            past_key_values=past_key_values, use_cache=use_cache,
                            output_attentions=False, output_hidden_states=False, return_dict=True)
        logits = self.speech_head(output.last_hidden_state[:, -1:, :])
        if single:
            logits = logits.expand(2, -1, -1)
        return CausalLMOutputWithCrossAttentions(logits=logits, past_key_values=output.past_key_values)
    T3HuggingfaceBackend.forward = forward
