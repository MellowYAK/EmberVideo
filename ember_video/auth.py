"""Separate OAuth store with PKCE (MCP SDK) and local-owner approval."""
import asyncio,hashlib,json,re,secrets,sqlite3,time
from urllib.parse import urlsplit
from mcp.server.auth.provider import AuthorizationCode,RefreshToken,AccessToken,TokenError,AuthorizeError,RegistrationError,construct_redirect_uri
from mcp.shared.auth import OAuthClientInformationFull,OAuthToken
from .config import HOME,PUBLIC
SCOPE='audio'
def digest(value):return hashlib.sha256(value.encode()).hexdigest()
class db:
    def __enter__(self):
        HOME.mkdir(parents=True,exist_ok=True)
        self.conn=sqlite3.connect(HOME/'oauth.sqlite',timeout=20)
        self.conn.execute('CREATE TABLE IF NOT EXISTS records(kind TEXT,id TEXT,data TEXT,expires REAL,PRIMARY KEY(kind,id))')
        return self.conn
    def __exit__(self,kind,value,trace):
        try:
            if kind:self.conn.rollback()
            else:self.conn.commit()
        finally:self.conn.close()
def put(conn,kind,key,data,expires=0):
    conn.execute('INSERT OR REPLACE INTO records VALUES(?,?,?,?)',(kind,key,json.dumps(data),expires))
def get(conn,kind,key):
    row=conn.execute('SELECT data FROM records WHERE kind=? AND id=? AND (expires=0 OR expires>?)',(kind,key,time.time())).fetchone()
    return json.loads(row[0]) if row else None
def consume(conn,kind,key):
    value=get(conn,kind,key)
    if not value:raise TokenError('invalid_grant')
    conn.execute('DELETE FROM records WHERE kind=? AND id=?',(kind,key));return value
def issue(conn,client,subject):
    if not get(conn,'grant',subject):raise TokenError('invalid_grant')
    access=secrets.token_urlsafe(36);refresh=secrets.token_urlsafe(48);now=time.time()
    data=dict(client_id=client,subject=subject,scopes=[SCOPE],resource=PUBLIC+'/mcp',expires_at=int(now+3600))
    put(conn,'access',digest(access),data,now+3600)
    put(conn,'refresh',digest(refresh),{**data,'expires_at':int(now+2592000)},now+2592000)
    return OAuthToken(access_token=access,token_type='Bearer',expires_in=3600,refresh_token=refresh,scope=SCOPE)
class Provider:
    def __init__(self):self.metadata_slots=asyncio.Semaphore(4)
    async def get_client(self,client_id):
        with db() as c:data=get(c,'client',client_id)
        if data:return OAuthClientInformationFull(**data)
        # The public metadata client path mirrors YakIndex; no cross-project import.
        if isinstance(client_id,str) and client_id.startswith('https://'):
            from .client_metadata import fetch
            try:
                async with self.metadata_slots:
                    metadata=await asyncio.to_thread(fetch,client_id)
                if metadata.get('token_endpoint_auth_method','none')!='none':return None
                client=OAuthClientInformationFull(**{**metadata,'client_id':client_id})
                await self.register_client(client)
                with db() as c:put(c,'client',client_id,client.model_dump(mode='json'),time.time()+3600)
                return client
            except (OSError,ValueError,TypeError,RegistrationError):return None
        return None
    async def register_client(self,client_info):
        uris=client_info.redirect_uris or []
        if not 1<=len(uris)<=8:raise RegistrationError('invalid_redirect_uri')
        for uri in uris:
            if not redirect_ok(str(uri)):raise RegistrationError('invalid_redirect_uri')
        if client_info.token_endpoint_auth_method not in (None,'none','client_secret_basic','client_secret_post'):
            raise RegistrationError('invalid_client_metadata')
        with db() as c:
            c.execute('DELETE FROM records WHERE expires>0 AND expires<?',(time.time(),))
            if c.execute("SELECT count(*) FROM records WHERE kind='client'").fetchone()[0]>=100:raise RegistrationError('invalid_client_metadata')
            put(c,'client',client_info.client_id,client_info.model_dump(mode='json'),time.time()+90*86400)
    async def authorize(self,client,params):
        if params.resource not in (None,PUBLIC+'/mcp') or params.scopes not in (None,[],[SCOPE]):raise AuthorizeError('invalid_scope')
        ticket=secrets.token_urlsafe(32)
        pairing=secrets.token_hex(6).upper()
        with db() as c:
            c.execute('DELETE FROM records WHERE expires>0 AND expires<?',(time.time(),))
            if c.execute("SELECT count(*) FROM records WHERE kind='request'").fetchone()[0]>=100:raise AuthorizeError('temporarily_unavailable')
            put(c,'request',digest(ticket),dict(client_id=client.client_id,client_name=client.client_name,pairing=pairing,params=params.model_dump(mode='json')),time.time()+600)
        return PUBLIC+'/consent?ticket='+ticket
    async def load_authorization_code(self,client,authorization_code):
        with db() as c:data=get(c,'code',digest(authorization_code))
        return AuthorizationCode(code=authorization_code,**data) if data else None
    async def exchange_authorization_code(self,client,authorization_code):
        with db() as c:
            c.execute('BEGIN IMMEDIATE');data=consume(c,'code',digest(authorization_code.code))
            if data['client_id']!=client.client_id:raise TokenError('invalid_grant')
            return issue(c,client.client_id,data['subject'])
    async def load_refresh_token(self,client,refresh_token):
        with db() as c:data=get(c,'refresh',digest(refresh_token))
        return RefreshToken(token=refresh_token,**data) if data else None
    async def exchange_refresh_token(self,client,refresh_token,scopes):
        with db() as c:
            c.execute('BEGIN IMMEDIATE');data=consume(c,'refresh',digest(refresh_token.token))
            if data['client_id']!=client.client_id or scopes!=[SCOPE]:raise TokenError('invalid_grant')
            return issue(c,client.client_id,data['subject'])
    async def load_access_token(self,token):
        with db() as c:
            data=get(c,'access',digest(token))
            if data and not get(c,'grant',data['subject']):data=None
        return AccessToken(token=token,**data) if data else None
    async def revoke_token(self,token):
        with db() as c:c.execute("DELETE FROM records WHERE kind='grant' AND id=?",(token.subject,))
provider=Provider()
def redirect_ok(value):
    # Same independent OAuth client policy as YakIndex: HTTPS or native loopback.
    if not isinstance(value,str) or len(value)>2048 or not value.isascii() or any(ord(ch)<33 for ch in value) or chr(92) in value:return False
    try:
        uri=urlsplit(value)
        return bool(uri.hostname and not uri.username and not uri.password and not uri.fragment
                    and (uri.port is None or 1<=uri.port<=65535)
                    and (uri.scheme=='https' or (uri.scheme=='http' and uri.hostname in ('localhost','127.0.0.1','::1'))))
    except ValueError:return False

def pending():
    with db() as c:
        rows=c.execute("SELECT id,data,expires FROM records WHERE kind='request' AND expires>? ORDER BY expires",(time.time(),)).fetchall()
    return [dict(id=key,client_name=data.get('client_name') or data['client_id'],
                 redirect_uri=data['params']['redirect_uri'],expires_at=expiry)
            for key,raw,expiry in rows for data in [json.loads(raw)]]

def approval_preview(code):
    normalized=str(code).strip().replace('-','').replace(' ','').upper()
    if not re.fullmatch('[0-9A-F]{12}',normalized):raise ValueError('invalid_pairing_code')
    with db() as c:
        rows=c.execute("SELECT id,data FROM records WHERE kind='request' AND expires>?",(time.time(),)).fetchall()
    for key,raw in rows:
        data=json.loads(raw)
        if secrets.compare_digest(data.get('pairing',''),normalized):
            return dict(id=key,client_name=data.get('client_name') or data['client_id'],
                        redirect_uri=data['params']['redirect_uri'])
    raise ValueError('invalid_pairing_code')

def approval_by_code(code,allow):
    normalized=str(code).strip().replace('-','').replace(' ','').upper()
    if not re.fullmatch('[0-9A-F]{12}',normalized):raise ValueError('invalid_pairing_code')
    with db() as c:
        rows=c.execute("SELECT id,data FROM records WHERE kind='request' AND expires>?",(time.time(),)).fetchall()
    key=next((key for key,raw in rows if secrets.compare_digest(json.loads(raw).get('pairing',''),normalized)),None)
    if key is None:raise ValueError('invalid_pairing_code')
    return approve(key,allow,normalized)
def approve(key,allow,code=''):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        data=get(c,'request',key)
        if not data:raise ValueError('expired_pairing')
        normalized=str(code).strip().replace('-','').replace(' ','').upper()
        if allow and (not data.get('pairing') or not secrets.compare_digest(data['pairing'],normalized)):
            raise ValueError('invalid_pairing_code')
        consume(c,'request',key)
        p=data['params']
        if allow:
            subject=secrets.token_hex(16);code=secrets.token_urlsafe(36)
            put(c,'grant',subject,dict(client_id=data['client_id']),time.time()+2592000)
            put(c,'code',digest(code),dict(client_id=data['client_id'],subject=subject,scopes=[SCOPE],resource=PUBLIC+'/mcp',expires_at=time.time()+120,code_challenge=p['code_challenge'],redirect_uri=p['redirect_uri'],redirect_uri_provided_explicitly=p['redirect_uri_provided_explicitly']),time.time()+120)
            url=construct_redirect_uri(p['redirect_uri'],code=code,state=p.get('state'),iss=PUBLIC)
        else:url=construct_redirect_uri(p['redirect_uri'],error='access_denied',state=p.get('state'),iss=PUBLIC)
        put(c,'approved',key,dict(url=url),time.time()+120)
