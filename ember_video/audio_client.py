"""HTTP-only adapter usable without importing an inference engine."""
import json, urllib.request
import urllib.error
from .config import t
from .config import AUDIO

def request(path, data=None, *, form=False, binary=False, timeout=30):
    headers={'X-Ember-Request':'1'}
    if data is not None:
        if form:
            from urllib.parse import urlencode
            data=urlencode({'spec':json.dumps(data)}).encode()
            headers['Content-Type']='application/x-www-form-urlencoded'
        else:
            data=json.dumps(data).encode();headers['Content-Type']='application/json'
    req=urllib.request.Request(AUDIO+path,data=data,headers=headers)
    # The administrator configures this address; no model-supplied URLs.
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            return response.read() if binary else json.load(response)
    except urllib.error.HTTPError as exc:
        # Preserve local translated errors for every GPT tool, never raw HTML,
        # provider response bodies or validation payloads containing user input.
        try:detail=json.loads(exc.read(65536)).get('detail')
        except (ValueError,AttributeError):detail=None
        raise RuntimeError(detail if isinstance(detail,str) and len(detail)<=2000 else t('request_failed')) from None
