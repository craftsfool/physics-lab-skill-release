#!/usr/bin/env python3
"""Fetch one authorized reference module; standard library only."""
import argparse, hashlib, json, os, re, sys, tempfile, uuid
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit, urlunsplit
from urllib.error import HTTPError, URLError

TOPICS = {'purpose','theory','instruments','procedure','data_processing','uncertainty','questions','discussion'}
DEFAULT_URL = 'https://physics-lab-reference-api.vercel.app/api/reference'
MAX_BYTES = 16000
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def endpoint(value):
    p=urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.query or p.fragment or p.path!='/api/reference':
        raise ValueError('Use an HTTPS endpoint ending in /api/reference without credentials, query or fragment.')
    return value

def device_id(url):
    """One random installation ID per API origin. Never read hardware identifiers."""
    if os.name == 'nt':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData/Roaming')
    else:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    folder = base / 'physics-lab-report'
    origin = urlsplit(url).netloc.lower()
    suffix = '' if origin == urlsplit(DEFAULT_URL).netloc else '-' + hashlib.sha256(origin.encode()).hexdigest()[:20]
    path = folder / ('device-id' + suffix)
    try:
        if not base.is_absolute() or folder.is_symlink() or path.is_symlink():
            raise ValueError('Invalid device configuration path.')
        if not path.exists():
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            # Publish a complete private file without replacing another process's ID.
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as staged:
                staged.write(str(uuid.uuid4()).encode('ascii'))
            try:
                os.link(staged.name, path)
            except FileExistsError:
                pass
            finally:
                os.unlink(staged.name)
        if path.is_symlink() or not path.is_file():
            raise ValueError('Invalid device configuration path.')
        with path.open('rb') as f:
            value = f.read(37)
        if not re.fullmatch(rb'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}', value):
            raise ValueError('Invalid device ID file. Check the physics-lab-report configuration directory.')
        return value.decode('ascii')
    except OSError:
        # Read-only environments share the legacy per-IP allowance. Never rotate IDs on each call.
        return None

def post_json(url, token, payload, opener=None, protection_bypass=None):
    if token and not re.fullmatch(r'plr_[A-Za-z0-9_-]{43}', token):
        raise ValueError('Missing or invalid API credential.')
    body = json.dumps(payload).encode()
    headers={'Content-Type':'application/json','Accept':'application/json'}
    if token:
        headers['Authorization']='Bearer '+token
    if protection_bypass:
        if not re.fullmatch(r'[A-Za-z0-9_-]{16,256}',protection_bypass):
            raise ValueError('Invalid deployment access configuration.')
        headers['x-vercel-protection-bypass']=protection_bypass
    identity = device_id(url)
    if identity:
        headers['X-Physics-Device-Id'] = identity
    req=Request(url,data=body,headers=headers,method='POST')
    try:
        with (opener or build_opener(NoRedirect())).open(req,timeout=20) as response:
            if response.headers.get_content_type()!='application/json': raise ValueError('Invalid response type.')
            raw=response.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES: raise ValueError('Response exceeds client limit.')
    except HTTPError as error:
        error.close()
        if error.code == 429:
            delay = (error.headers or {}).get('Retry-After', '')
            suffix = f'，请在 {delay} 秒后重试' if re.fullmatch('[0-9]{1,5}', delay) else ''
            scope = (error.headers or {}).get('X-Quota-Scope')
            label = '当前设备' if scope == 'device' and identity else '当前公网 IP'
            raise ValueError('HTTP 429 ' + label + ' 的资料请求已达限额' + suffix + '。') from None
        raise ValueError('Reference API returned HTTP '+str(error.code)+'.') from None
    except (URLError,TimeoutError):
        raise ValueError('Reference API unavailable.') from None
    return json.loads(raw)

def fetch(url, token, experiment, library, topic, opener=None, protection_bypass=None):
    endpoint(url)
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,47}', experiment) or library not in {'textbook', 'senior'} or topic not in TOPICS:
        raise ValueError('Invalid experiment, library or topic.')
    data = post_json(url, token, dict(experiment=experiment, library=library, topic=topic), opener, protection_bypass)
    allowed={'schema_version','experiment','library','topic','version','summary','key_points','formulas','figures','sources','retrieved_at'}
    if not isinstance(data,dict) or set(data)!=allowed or data['schema_version']!=1 or data['experiment']!=experiment or data['library']!=library or data['topic']!=topic:
        raise ValueError('Response schema or module mismatch.')
    return data

def preview(url, token, experiment, opener=None, protection_bypass=None):
    base = urlsplit(endpoint(url))
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,47}', experiment):
        raise ValueError('Invalid experiment.')
    chapter_url = urlunsplit((base.scheme, base.netloc, '/api/chapter', '', ''))
    data = post_json(chapter_url, token, dict(experiment=experiment), opener, protection_bypass)
    fields = {'schema_version', 'title', 'pages', 'expires_at', 'preview_path'}
    if (not isinstance(data, dict) or set(data) != fields or data['schema_version'] != 1
            or not isinstance(data['title'], str)
            or type(data['pages']) is not int or data['pages'] < 1
            or type(data['expires_at']) is not int or data['expires_at'] <= 0
            or not isinstance(data['preview_path'], str)
            or not re.fullmatch(r'/api/chapter-preview\?ticket=[A-Za-z0-9_-]{43}', data['preview_path'])):
        raise ValueError('Invalid chapter preview response.')
    return dict(title=data['title'], pages=data['pages'], expires_at=data['expires_at'],
                preview_url=f'{base.scheme}://{base.netloc}{data["preview_path"]}')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--experiment', required=True)
    p.add_argument('--library', choices=['textbook', 'senior'])
    p.add_argument('--topic', choices=sorted(TOPICS))
    p.add_argument('--preview', action='store_true', help='Request an authorized chapter preview URL.')
    p.add_argument('--device', action='store_true', help=argparse.SUPPRESS)  # Legacy flag, no credentials.
    args = p.parse_args()
    if args.preview and (args.library or args.topic):
        p.error('--preview does not take --library or --topic')
    if not args.preview and not (args.library and args.topic):
        p.error('module queries require --library and --topic')
    try:
        url = os.environ.get('PHYSICS_LAB_API_URL') or DEFAULT_URL
        token = ''
        bypass = os.environ.get('PHYSICS_LAB_DEPLOYMENT_BYPASS') if url != DEFAULT_URL else None
        if args.preview:
            data = preview(url, token, args.experiment, protection_bypass=bypass)
        else:
            data = fetch(url, token, args.experiment, args.library, args.topic, protection_bypass=bypass)
        sys.stdout.write(json.dumps(data,ensure_ascii=False)+'\n')
    except (ValueError,OSError,json.JSONDecodeError) as error:
        # Only controlled validation errors reach the terminal; never HTTP bodies or credentials.
        print(str(error) if isinstance(error,ValueError) and not isinstance(error,json.JSONDecodeError) else 'Could not parse reference module.',file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
