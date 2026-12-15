"""Public HTTPS image transfer without importing the game or its database."""
import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urlsplit, urljoin
from .config import t

class Pinned(http.client.HTTPSConnection):
    def __init__(self,host,address):
        super().__init__(host,timeout=20,context=ssl.create_default_context())
        self.address=address
    def connect(self):
        sock=socket.create_connection((self.address,443),timeout=20)
        self.sock=self._context.wrap_socket(sock,server_hostname=self.host)

def download(url, *, destination=None, limit=20*1024*1024):
    for _ in range(4):
        parsed=urlsplit(url)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None,443):
            raise ValueError(t('media_import_failed'))
        addresses={a[4][0] for a in socket.getaddrinfo(parsed.hostname,443,type=socket.SOCK_STREAM)}
        if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses): raise ValueError(t('media_import_failed'))
        connection=Pinned(parsed.hostname,sorted(addresses)[0])
        try:
            connection.request('GET',(parsed.path or '/')+('?' + parsed.query if parsed.query else ''),headers={'Accept-Encoding':'identity'})
            response=connection.getresponse()
            if response.status in (301,302,303,307,308):
                url=urljoin(url,response.getheader('Location','')); continue
            if response.status!=200 or int(response.getheader('Content-Length','0'))>limit: raise ValueError(t('media_import_failed'))
            if destination is not None:
                total=0
                with destination.open('wb') as output:
                    while chunk:=response.read(1024*1024):
                        total+=len(chunk)
                        if total>limit: raise ValueError(t('media_import_failed'))
                        output.write(chunk)
                return total
            data=response.read(limit+1)
            if len(data)>limit: raise ValueError(t('media_import_failed'))
            return data
        finally: connection.close()
    raise ValueError(t('media_import_failed'))
