"""Build source-linked, boundary-safe SFT rows from approved local documents.

This transforms (does not invent) source conversation/Q&A pairs. It reads only
manifest records explicitly approved for training; it never reads evaluation
folders. Generated splits are grouped by complete source conversation/QA record.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, re
from collections import Counter
from pathlib import Path
from typing import Iterable

try:
    from .validate_english_manifest import validate_english_manifest
except ImportError:
    from validate_english_manifest import validate_english_manifest

ROOT = Path(__file__).resolve().parent
DEFAULT_MANIFEST = ROOT / 'data_sources_en_candidate.csv'
DEFAULT_DOCS = ROOT / 'data' / 'candidate_documents'
DEFAULT_OUTPUT = ROOT / 'data' / 'pipeline_redesign_v1'
ROLE_RE = re.compile(r'^(User|Assistant):\s*(.*?)\s*$', re.I)


def provenance(source: dict, record_id: str, task: str) -> dict:
    return {'task':task,'source_document_id':source['document_id'],
      'source_category':source['source_category'],'source_revision':source['source_revision'],
      'source_url':source['source_url'],'source_license':source['license'],
      'permitted_use':source['permitted_use'],'attribution_required':source['attribution_required'],
      'rights_review_status':source['rights_review_status'],
      'source_attribution':source.get('notes',''),'source_record_id':record_id}


def read_manifest(path: Path) -> list[dict[str,str]]:
    validate_english_manifest(path)
    with path.open(encoding='utf-8-sig', newline='') as f:
        return [r for r in csv.DictReader(f) if r.get('split') == 'train' and r.get('rights_review_status') == 'approved']


def parse_dialogue_blocks(text: str) -> list[list[tuple[str,str]]]:
    """Parse blank-line-separated conversations; retain only complete role turns."""
    blocks=[]; current=[]
    for line in text.splitlines():
        m=ROLE_RE.match(line.strip())
        if m:
            role=m.group(1).title(); body=m.group(2).strip()
            if body: current.append((role,body))
        elif not line.strip() and current:
            blocks.append(current); current=[]
    if current: blocks.append(current)
    # A new user after a complete assistant exchange without a blank delimiter
    # still belongs to the same conversation, preserving authentic multi-turn context.
    return [b for b in blocks if b]


def conversation_rows(text: str, source: dict, *, source_label: str) -> list[dict]:
    rows=[]
    for bi, turns in enumerate(parse_dialogue_blocks(text)):
        history=[]
        for ri,(role,content) in enumerate(turns):
            if role == 'Assistant' and any(r=='User' for r,_ in history):
                prompt='\n'.join(f'{r}: {t}' for r,t in history) + '\nAssistant:'
                record_id=f'{source["document_id"]}:conversation:{bi}:assistant:{ri}'
                rows.append({**provenance(source,record_id,'conversation'),
                    'prompt':prompt,'response':content,'source_label':source_label})
            history.append((role,content))
    return rows


def faq_rows(text: str, source: dict) -> list[dict]:
    # Input format is explicit Question:/Answer: pairs; discard malformed, empty,
    # overly long or reference-only items. Keep original answer text verbatim.
    rows=[]; q=None; answer=[]; expecting=False
    def flush():
        nonlocal q,answer,expecting
        a=' '.join(x.strip() for x in answer if x.strip()).strip()
        if (q and '?' in q and a and len(q)<=700 and len(a)<=1200
            and not re.fullmatch(r'\([^)]*\)',a) and '[](' not in a and '#)' not in a):
            n=len(rows)
            record_id=f'{source["document_id"]}:faq:{n}'
            rows.append({**provenance(source,record_id,'question_answer'),
                'prompt':f'According to The Turing Way FAQ, {q}','response':a,
                'source_label':'source FAQ pair; project context added to prompt'})
        q=None; answer=[]; expecting=False
    for line in text.splitlines():
        s=line.strip()
        if s.startswith('Question:'):
            if q is not None: flush()
            q=s[len('Question:'):].strip(); answer=[]; expecting=True
        elif s.startswith('Answer:') and q is not None:
            answer=[s[len('Answer:'):].strip()]; expecting=False
        elif q is not None and not expecting:
            if not s: flush()
            else: answer.append(s)
    if q is not None: flush()
    return rows


def seed_qa_rows(text: str, source: dict) -> list[dict]:
    rows=[]
    for li,line in enumerate(text.splitlines()):
        line=line.strip()
        if line.count('?') != 1 or line.startswith('Examples:'): continue
        # Only admit one complete question followed by a capitalized answer clause.
        # Exclude sentence fragments where prose happens to contain a question mark.
        q,a=line.split('?',1); q=q.strip(); a=a.strip()
        if q and a and a[0].isupper() and len(q)<=200 and len(a)<=500:
            record_id=f'{source["document_id"]}:line:{li+1}'
            rows.append({**provenance(source,record_id,'question_answer'),
                'prompt':f'Question: {q}?','response':a,'source_label':'first-party paired example'})
    return rows


def seed_explanation_rows(text: str, source: dict) -> list[dict]:
    rows=[]
    for li,line in enumerate(text.splitlines()):
        match=re.match(r'^(Who|What|Where|When|Why|How) asks? (.+?)\.\s*(?:.+)?$',line.strip(),re.I)
        if not match: continue
        term,meaning=match.group(1),match.group(2).strip()
        rid=f'{source["document_id"]}:explanation:{li+1}'
        rows.append({**provenance(source,rid,'explanation'),
          'prompt':f'In this lesson, what does “{term}” ask about?',
          'response':meaning,'source_label':'source-derived definition; answer text retained verbatim'})
    return rows


def seed_dialogue_rows(text: str, source: dict) -> list[dict]:
    """Convert clearly delimited first-party A/B dialogues into assistant turns."""
    rows=[]; turns=[]; start_line=0
    def flush():
        nonlocal turns,start_line
        history=[]
        for index,(speaker,body) in enumerate(turns):
            role='User' if speaker=='A' else 'Assistant'
            if role=='Assistant' and history:
                rid=f'{source["document_id"]}:dialogue:{start_line}:assistant:{index}'
                prompt='\n'.join(f'{r}: {t}' for r,t in history)+'\nAssistant:'
                rows.append({**provenance(source,rid,'conversation'),'prompt':prompt,
                    'response':body,'source_label':'first-party authored dialogue; A/B roles mapped to User/Assistant'})
            history.append((role,body))
        turns=[]; start_line=0
    for li,line in enumerate(text.splitlines(),1):
        match=re.match(r'^([AB]):\s*(.+?)\s*$',line.strip())
        if match:
            if not turns:start_line=li
            turns.append((match.group(1),match.group(2)))
        elif not line.strip() and turns: flush()
    if turns:flush()
    return rows


def seed_reading_qa_rows(text: str, source: dict) -> list[dict]:
    """Pair numbered first-party passage questions/answers without answer synthesis."""
    rows=[]
    sections=re.split(r'(?=^LESSON \d+:)',text,flags=re.M)
    for si,section in enumerate(sections):
        lines=section.splitlines()
        qpos=next((i for i,l in enumerate(lines) if l.strip()=='Questions:'),None)
        if qpos is None: continue
        apos=next((i for i in range(qpos+1,len(lines)) if lines[i].strip()=='Answers:'),None)
        if apos is None: continue
        passage=' '.join(l.strip() for l in lines[:qpos] if l.strip() and not l.strip().startswith('LESSON '))
        questions={}; answers={}
        for target,subset in ((questions,lines[qpos+1:apos]),(answers,lines[apos+1:])):
            for line in subset:
                m=re.match(r'^\s*(\d+)\.\s*(.+?)\s*$',line)
                if m:target[m.group(1)]=m.group(2)
                elif not line.strip() and target is questions: continue
                elif target is answers and not line.strip(): break
        for number in sorted(questions.keys() & answers.keys(),key=int):
            q=questions[number]; a=answers[number]
            rid=f'{source["document_id"]}:reading:{si}:{number}'
            rows.append({**provenance(source,rid,'question_answer'),
                'prompt':f'Use this passage to answer the question.\nPassage: {passage}\nQuestion: {q}',
                'response':a,'source_label':'first-party passage QA; source answer verbatim'})
    return rows


def grouped_split(rows: list[dict], *, validation_fraction: float=.1) -> tuple[list[dict],list[dict]]:
    if not 0 < validation_fraction < .5: raise ValueError('validation_fraction must be between 0 and .5')
    def group(r): return r['source_record_id'].rsplit(':assistant:',1)[0] if ':assistant:' in r['source_record_id'] else r['source_record_id']
    group_tasks={}
    for row in rows: group_tasks.setdefault(group(row),set()).add(row['task'])
    groups=sorted(group_tasks)
    rank=lambda g:int(hashlib.sha256(g.encode()).hexdigest()[:8],16)/0xffffffff
    val_groups={g for g in groups if rank(g)<validation_fraction}
    # Stratify by task while keeping every complete source group intact.
    for task in sorted({r['task'] for r in rows}):
        task_groups=[g for g in groups if task in group_tasks[g]]
        if len(task_groups)>1 and not any(g in val_groups for g in task_groups):
            val_groups.add(min(task_groups,key=rank))
        if len(task_groups)>1 and all(g in val_groups for g in task_groups):
            val_groups.remove(max(task_groups,key=rank))
    # Ensure both partitions exist without splitting a group.
    if len(groups)>1 and not val_groups: val_groups={groups[-1]}
    if len(groups)>1 and len(val_groups)==len(groups): val_groups.remove(groups[0])
    # Avoid identical normalized prompts straddling SFT train/development. Move
    # entire affected source conversations/records to train; do not split turns.
    normalize=lambda text:' '.join(text.casefold().split())
    while True:
        train_prompts={normalize(r['prompt']) for r in rows if group(r) not in val_groups}
        conflicting={group(r) for r in rows if group(r) in val_groups and normalize(r['prompt']) in train_prompts}
        if not conflicting: break
        val_groups-=conflicting
    train=[r for r in rows if group(r) not in val_groups]
    val=[r for r in rows if group(r) in val_groups]
    return train,val


def build(manifest: Path, documents: Path) -> tuple[list[dict],dict,list[dict]]:
    records=read_manifest(manifest); rows=[]; preserved=Counter(); used=[]; source_documents=[]
    for record in records:
        path=documents / record['file_name']
        if not path.is_file(): raise FileNotFoundError(f"Approved source payload missing: {path}")
        raw=path.read_bytes()
        actual=hashlib.sha256(raw).hexdigest()
        if actual != record['content_sha256']:
            raise ValueError(f"Approved source hash mismatch for {path.name}: {actual}")
        text=raw.decode('utf-8')
        category=record['source_category']; preserved[category]+=1
        source_documents.append({**provenance(record,record['document_id'],'source_document'),
                                 'content_sha256':actual,'content':text})
        if record['document_id']=='the-turing-way-question_answer-train-abfcc286b9':
            rows.extend(faq_rows(text,record)); used.append(record['document_id'])
        elif record['document_id']=='basic-english-seed-v1':
            rows.extend(seed_qa_rows(text,record))
            rows.extend(seed_explanation_rows(text,record))
            rows.extend(seed_dialogue_rows(text,record))
            rows.extend(seed_reading_qa_rows(text,record))
            used.append(record['document_id'])
    if not rows: raise ValueError('No approved structured conversation or QA examples found.')
    # Exact prompt/response duplicates across source records are retained only once;
    # provenance of the first deterministic record is retained in the surviving row.
    seen=set(); dedup=[]
    for row in rows:
        key=(row['prompt'],row['response'])
        if key not in seen: seen.add(key); dedup.append(row)
    rows=dedup
    train,val=grouped_split(rows)
    report={'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest(),
      'approved_train_documents_by_category':dict(sorted(preserved.items())),
      'structured_source_documents':used,'examples':len(rows),'train_examples':len(train),'validation_examples':len(val),
      'train_tasks':dict(Counter(r['task'] for r in train)),'validation_tasks':dict(Counter(r['task'] for r in val)),
      'split_unit':'complete conversation or source QA record; no split group overlaps',
      'source_document_payload_count':len(source_documents),
      'source_document_payloads_by_category':dict(sorted(preserved.items())),
      'rights_note':'Every emitted row and preserved document carries source ID, revision, URL, licence, permitted-use status and attribution metadata. This compiler verifies manifest hashes/status but makes no legal or quality judgments.'}
    return train+val,report,source_documents


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--manifest',type=Path,default=DEFAULT_MANIFEST); ap.add_argument('--documents',type=Path,default=DEFAULT_DOCS); ap.add_argument('--output-dir',type=Path,default=DEFAULT_OUTPUT); ap.add_argument('--validation-fraction',type=float,default=.1); a=ap.parse_args()
    rows,report,source_documents=build(a.manifest,a.documents); train,val=grouped_split(rows,validation_fraction=a.validation_fraction)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    source_path=a.output_dir/'approved_source_documents.jsonl'
    source_path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in source_documents),encoding='utf-8')
    report['approved_source_documents_sha256']=hashlib.sha256(source_path.read_bytes()).hexdigest()
    for name,data in [('train',train),('validation',val)]:
        path=a.output_dir/f'{name}.jsonl'; path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
        report[f'{name}_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    report['validation_fraction_requested']=a.validation_fraction
    (a.output_dir/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__': main()