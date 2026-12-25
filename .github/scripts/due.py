"""Put every podcast episode whose release time has passed into feed.xml, once (feed_add.py refuses a second time).
The list of due episodes comes from the office database (podcast_feed_due: approved, released, not stopped); the files come
from the office site, where the release Action puts them a day before. Only the sound file that was approved is accepted
(sha256 from the release manifest). Prints the episodes that were added."""
import datetime as dt, email.utils, hashlib, json, os, pathlib, subprocess, sys, tempfile, urllib.error, urllib.request

REPO = pathlib.Path(__file__).resolve().parents[2]
RAW = 'https://raw.githubusercontent.com/dabullaw-glitch/dabul-office/main/media/podcast/'


def get(url, headers=None, data=None):
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}), timeout=120).read()


def due():
    if os.environ.get('DUE_FILE'):
        return json.load(open(os.environ['DUE_FILE'], encoding='utf-8'))
    k = os.environ['KEY']
    return json.loads(get('https://mgjmnvpnovkewvqevjmz.supabase.co/rest/v1/rpc/podcast_feed_due',
                          {'apikey': k, 'content-type': 'application/json'}, b'{}'))


added = []
for d in due():
    ep = d['ep']
    if f'episodes/{ep}.mp3' in (REPO / 'feed.xml').read_text(encoding='utf-8'):
        continue
    try:
        man = json.loads(get(f'{RAW}release/{ep}.json')); want = next(x for x in man['files'] if x['path'].endswith('.mp3'))
        with tempfile.TemporaryDirectory() as t:
            p = pathlib.Path(t) / 'media/podcast'; p.mkdir(parents=True)
            mp3 = get(f'{RAW}{ep}.mp3')
            if hashlib.sha256(mp3).hexdigest() != want['sha256']:
                raise ValueError('the sound file is not the approved one')
            (p / f'{ep}.mp3').write_bytes(mp3); (p / f'{ep}.jpg').write_bytes(get(f'{RAW}{ep}.jpg'))
            meta = pathlib.Path(t) / 'meta.json'
            meta.write_text(json.dumps({'n': d['n'], 'title': d['title'], 'description': d['description'], 'mix': {
                'mp3': f'media/podcast/{ep}.mp3', 'duration': d['duration'], 'covers': {'episode': f'media/podcast/{ep}.jpg'}}}), encoding='utf-8')
            when = email.utils.format_datetime(dt.datetime.fromisoformat(d['release']))
            subprocess.run([sys.executable, str(REPO / '.github/scripts/feed_add.py'), '--repo', str(REPO), '--office', t,
                            '--ep', ep, '--meta', str(meta), '--pubdate', when], check=True, stdout=sys.stderr)
        import xml.dom.minidom
        xml.dom.minidom.parse(str(REPO / 'feed.xml'))
        added.append(ep)
    except (urllib.error.URLError, StopIteration, ValueError) as e:
        print(ep, 'not ready:', e, file=sys.stderr)
print(' '.join(added))
