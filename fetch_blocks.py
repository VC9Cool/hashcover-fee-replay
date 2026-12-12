"""Retrieve 18 consecutive Esplora blocks ending at our Bitview stock snapshot."""
from pathlib import Path
import json, hashlib, time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
API = 'https://blockstream.info/api/'
TIP = '000000000000000000010fd30cb8bb92620ca8e097114649b5defaeaef8947ed'


def fetch(route, target):
    if not target.exists():
        for attempt in range(3):
            try:
                with urlopen(Request(API + route, headers={'User-Agent': 'BlockShapeResearch/1.0'}), timeout=45) as r:
                    data = r.read()
                target.write_bytes(data)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(5)
        time.sleep(1)
    return target.read_bytes()


def download():
    blocks = json.loads(fetch('blocks/979764', ROOT / 'blocks.json'))
    blocks += json.loads(fetch('blocks/979754', ROOT / 'earlier.json'))[:8]
    assert blocks[0]['id'] == TIP and len(blocks) == 18
    stem = ROOT / 'raw'
    stem.mkdir(exist_ok=True)
    for i, b in enumerate(blocks):
        assert b['height'] == 979764-i and (i == 0 or blocks[i-1]['previousblockhash'] == b['id'])
        route = 'block/' + b['id'] + '/raw'
        data = fetch(route, stem / str(b['height']))
        assert len(data) == b['size']
        assert hashlib.sha256(hashlib.sha256(data[:80]).digest()).digest()[::-1].hex() == b['id']
        print(b['height'], hashlib.sha256(data).hexdigest(), API + route, flush=True)


if __name__ == '__main__':
    download()
