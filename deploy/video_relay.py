"""Install only a small HTTPS proxy and a second loopback SSH forwarding port."""
import hashlib,io,json
from pathlib import Path
HOST='178.128.45.70'
DOMAIN='video.178-128-45-70.sslip.io'

def tunnel_keepalives(config):
    import re
    pattern=r'(?ms)(^Match User ember-tunnel\s*\n)(.*?)(?=^Match\s|\Z)'
    def replace(match):
        body=re.sub(r'(?m)^[ \t]*ClientAlive(?:Interval|CountMax)[ \t]+.*\n','',match[2])
        return match[1]+' ClientAliveInterval 20\n ClientAliveCountMax 3\n'+body
    result,count=re.subn(pattern,replace,config)
    if count!=1:raise ValueError('video_relay_config_invalid')
    return result
def configure():
    import paramiko
    from getpass import getpass
    ROOT=Path(__file__).resolve().parents[1]
    from ember_video.config import t
    def password(host):return getpass(t('relay_password'))
    client=paramiko.SSHClient();client.load_system_host_keys(str(Path.home()/'.ssh/known_hosts'));client.set_missing_host_key_policy(paramiko.RejectPolicy())
    client.connect(HOST,username='root',password=password(HOST),look_for_keys=False,allow_agent=False,timeout=30)
    backup=ROOT/'.tools/deploy/video-relay-backup';backup.mkdir(parents=True,exist_ok=True)
    def run(cmd):
        _,out,err=client.exec_command(cmd,timeout=180)
        stdout=out.read();stderr=err.read()
        if out.channel.recv_exit_status():raise RuntimeError('video_relay_command_failed')
        return stdout
    def write(path,data):
        encoded=data.encode()
        with client.open_sftp() as sftp:
            try:
                with sftp.open(path,'rb') as f:old=f.read()
            except IOError:old=None
            if old==encoded:return
            if old is not None:
                saved=backup/(Path(path).name+'-'+hashlib.sha256(old).hexdigest()[:16])
                saved.write_bytes(old)
                if hashlib.sha256(saved.read_bytes()).digest()!=hashlib.sha256(old).digest():raise RuntimeError('backup_verification_failed')
            with sftp.open(path,'wb') as f:f.write(encoded)
    try:
        with client.open_sftp() as sftp:
            ssh=sftp.open('/etc/ssh/sshd_config.d/60-ember-tunnel.conf').read().decode()
            keys=sftp.open('/home/ember-tunnel/.ssh/authorized_keys').read().decode()
        if '127.0.0.1:18893' not in ssh:
            ssh=ssh.replace('PermitListen 127.0.0.1:18765','PermitListen 127.0.0.1:18765 127.0.0.1:18893')
            write('/etc/ssh/sshd_config.d/60-ember-tunnel.conf',ssh)
        # A dead client must not retain the reverse port forever after a reboot.
        # Existing live sessions are untouched; new sessions inherit keepalives.
        ssh=tunnel_keepalives(ssh)
        write('/etc/ssh/sshd_config.d/60-ember-tunnel.conf',ssh)
        if '127.0.0.1:18893' not in keys:
            keys=keys.replace('permitlisten="127.0.0.1:18765"','permitlisten="127.0.0.1:18765",permitlisten="127.0.0.1:18893"')
            write('/home/ember-tunnel/.ssh/authorized_keys',keys)
        run('/usr/sbin/sshd -t && systemctl reload ssh')
        http='server { listen 80; server_name '+DOMAIN+'; location ^~ /.well-known/acme-challenge/ { root /var/lib/letsencrypt; } location / { return 301 https://$host$request_uri; } }\n'
        exists=run('test -f /etc/letsencrypt/live/ember-video/fullchain.pem && echo yes || true').strip()
        if not exists:
            write('/etc/nginx/sites-available/ember-video',http)
            run('ln -sfn /etc/nginx/sites-available/ember-video /etc/nginx/sites-enabled/ember-video && nginx -t && systemctl reload nginx')
            run('/opt/ember-certbot/bin/certbot certonly --non-interactive --agree-tos --register-unsafely-without-email --webroot -w /var/lib/letsencrypt --cert-name ember-video -d '+DOMAIN)
        https='''server {
 listen 443 ssl;
 server_name DOMAIN;
 ssl_certificate /etc/letsencrypt/live/ember-video/fullchain.pem;
 ssl_certificate_key /etc/letsencrypt/live/ember-video/privkey.pem;
 ssl_protocols TLSv1.2 TLSv1.3;
 client_max_body_size 1m;
 location /image-upload/ {
  client_max_body_size 20m;
  proxy_pass http://127.0.0.1:18893;
  proxy_http_version 1.1;
  proxy_set_header Host DOMAIN;
  proxy_set_header X-Forwarded-Proto https;
  proxy_request_buffering off;
  proxy_read_timeout 120s;
 }
 location / {
  proxy_pass http://127.0.0.1:18893;
  proxy_http_version 1.1;
  proxy_set_header Host DOMAIN;
  proxy_set_header X-Forwarded-Proto https;
  proxy_set_header X-Forwarded-For $remote_addr;
  proxy_buffering off;
  proxy_max_temp_file_size 0;
  proxy_read_timeout 120s;
 }
}
'''.replace('DOMAIN',DOMAIN)
        write('/etc/nginx/sites-available/ember-video',http+https)
        run('ln -sfn /etc/nginx/sites-available/ember-video /etc/nginx/sites-enabled/ember-video && nginx -t && systemctl reload nginx')
    finally:client.close()
if __name__=='__main__':configure()
