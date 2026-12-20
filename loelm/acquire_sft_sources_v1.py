"""Fetch pinned SFT candidate data only from authorized GitHub hosts.

All artifacts are verified by SHA-256 before use. No Hugging Face, S3, Google
Cloud Storage, Drive, Taskmaster, or LoeLM reviewer/evaluation URLs are fetched.
"""
from __future__ import annotations
import argparse,hashlib,io,json,urllib.request,zipfile
from pathlib import Path

SOURCES={
 'ccpe':{'repo':'google-research-datasets/ccpe','revision':'2c9cd30f33f3a154b5a27d015333679262ff36f5','zip':'https://codeload.github.com/google-research-datasets/ccpe/zip/2c9cd30f33f3a154b5a27d015333679262ff36f5','files':{'data.json':'4ff051ea7ea60cf0f480c911c7e2cfed56434e2e2c9ea8965ac5e26365773f0a','README.md':'334e587e68cae97d935bf8a196634571f57f563d72583771bced1d26ac2cb98f'}},
 'squad':{'repo':'rajpurkar/SQuAD-explorer','revision':'eee5fdbf62f8613a7812b03419e6b29617b74fd1','zip':'https://codeload.github.com/rajpurkar/SQuAD-explorer/zip/eee5fdbf62f8613a7812b03419e6b29617b74fd1','files':{'train-v1.1.json':'3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955','dev-v1.1.json':'95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9','LICENSE':'9c92e90621a47dc8508ddd78f0ee41a7b6a8fd5d37fd00709ff1c6eb1a7d7019'}},
 'nq_open':{'repo':'google-research-datasets/natural-questions','revision':'fb26a3073b1fe636c97302890a27b491d6530130','files':{'NQ-open.train.jsonl':'0c93aaf13b12f855628489665e4ef85ffb8573ad444646f11f4fabdc57a0aabf','NQ-open.dev.jsonl':'f15567f38099f3615f5b8a685c0aef449c11ad90d3da3735e8d1b98115b40616','README.md':'8b675521da3fa142ac6bda38c9bcfcc8cff0e2d6128be53a062ed55fb53f7b87'}}}

def request(url:str,accept:str|None=None)->bytes:
    headers={'User-Agent':'LoeLM-Alternative-Data-Acquisition/1.0'}
    if accept:headers['Accept']=accept
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=90) as r:
        final=r.geturl()
        if not final.startswith(('https://github.com/','https://codeload.github.com/','https://api.github.com/')):
            raise ValueError(f'Refusing redirect outside authorized GitHub hosts: {final}')
        return r.read()
def check(data:bytes,expected:str,label:str)->bytes:
    actual=hashlib.sha256(data).hexdigest()
    if actual!=expected:raise ValueError(f'SHA-256 mismatch for {label}: {actual} != {expected}')
    return data
def acquire(root:Path):
    # Repositories are fetched only at the pinned commit and only required files are extracted.
    for key in ('ccpe','squad'):
        cfg=SOURCES[key];archive=request(cfg['zip']);z=zipfile.ZipFile(io.BytesIO(archive));base=f"{key}-{cfg['revision']}/" if key=='ccpe' else f"SQuAD-explorer-{cfg['revision']}/"
        subdir='dataset/' if key=='squad' else ''
        dest=root/key;dest.mkdir(parents=True,exist_ok=True)
        for name,digest in cfg['files'].items():
            source=base+(subdir+name if name.endswith('.json') else name)
            data=z.read(source);(dest/name).write_bytes(check(data,digest,f'{key}/{name}'))
    cfg=SOURCES['nq_open'];dest=root/'nq_open';dest.mkdir(parents=True,exist_ok=True)
    for name,digest in cfg['files'].items():
        url=f"https://api.github.com/repos/{cfg['repo']}/contents/nq_open/{name}?ref={cfg['revision']}"
        data=request(url,'application/vnd.github.raw+json')
        (dest/name).write_bytes(check(data,digest,f'nq_open/{name}'))
    summary={k:{'repo':v['repo'],'revision':v['revision'],'files':v['files']} for k,v in SOURCES.items()}
    (root/'acquisition_manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=Path('loelm/data/external_acquisition_v1/raw'));args=ap.parse_args()
    print(json.dumps(acquire(args.output),indent=2))
