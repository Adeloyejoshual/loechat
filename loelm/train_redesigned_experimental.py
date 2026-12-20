"""Opt-in pretrainer for the redesigned, BPE/long-context research pipeline.

This is only a guarded entry point; it does not execute unless explicitly run.
It requires exact existing candidate corpus/manifest hashes and saves only under
loelm/experimental_runs/. No existing checkpoint is accepted for warm-start.
"""
from __future__ import annotations
import hashlib
from pathlib import Path

try:
    from .train import parse_args, train
    from .validate_english_manifest import validate_english_manifest
    from .bpe_tokenizer import LoeLMBPETokenizer
    from .checkpoint_guard import require_output_under
except ImportError:
    from train import parse_args, train
    from validate_english_manifest import validate_english_manifest
    from bpe_tokenizer import LoeLMBPETokenizer
    from checkpoint_guard import require_output_under

ROOT=Path(__file__).resolve().parent
RUN_ROOT=ROOT/'experimental_runs'
PIPELINE_ROOT=RUN_ROOT/'pipeline-redesign-v1'
MANIFEST=ROOT/'data_sources_en_candidate.csv'
TRAIN_DATA=ROOT/'data'/'candidate_training.txt'
VALIDATION_DATA=ROOT/'data'/'candidate_validation.txt'
TOKENIZER=PIPELINE_ROOT/'tokenizer-2048.json'
PINNED={'manifest':'f4c278cc083bb8e40a5d594f91d95bf2cfe59ac82964042a0b08d4d930f68f01',
 'train':'a09994c4f76bcf28fc2c4d9e20d88c419d1729a203ee1e5a21ff228827b46c56',
 'validation':'f54152a2b5be9fc1824b4a57b998ab0de11c6436bd8c85510b74b0cf8944130f'}


def digest(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_exact_inputs(args)->None:
    # Check invocation policy before touching optional, untracked candidate corpora.
    if args.init_checkpoint is not None:
        raise ValueError('Redesigned tokenizer/context cannot warm-start from the byte-level v2 checkpoint; start from fresh weights.')
    if args.sequence_length<512:
        raise ValueError('The measured pipeline requires at least 512 BPE positions to avoid truncating nearly all long examples.')
    require_output_under(RUN_ROOT,args.output)
    for name,path in [('manifest',args.data_manifest),('train',args.data),('validation',args.validation_data)]:
        if path is None or not path.is_file(): raise FileNotFoundError(f'Required pinned {name} input missing: {path}')
        if digest(path)!=PINNED[name]: raise ValueError(f'{name} input hash differs from the reviewed pipeline v1 record.')
    validate_english_manifest(args.data_manifest)
    if args.tokenizer is None or args.tokenizer.expanduser().resolve()!=TOKENIZER.resolve():
        raise ValueError(f'Use the measured role-aware tokenizer artifact at {TOKENIZER}; no other tokenizer is authorized by this wrapper.')
    tok=LoeLMBPETokenizer.from_file(args.tokenizer)
    if tok.vocab_size!=2048 or tok.user_token_id is None or tok.assistant_token_id is None:
        raise ValueError('Tokenizer must have 2048 IDs and dedicated User:/Assistant: delimiters.')


def validate_pipeline_manifest(manifest_path:Path,data_path:Path)->dict:
    if digest(manifest_path)!=PINNED['manifest'] or digest(data_path)!=PINNED['train']:
        raise ValueError('Training manifest/data hash mismatch.')
    return validate_english_manifest(manifest_path)


def main()->None:
    args=parse_args(default_output=PIPELINE_ROOT/'pretrain-v1.pt',default_manifest=MANIFEST,
        manifest_help='Pinned approved English source manifest; exact hashes are enforced by this experimental entry point.',
        default_sequence_length=576)
    if args.validation_data is None: args.validation_data=VALIDATION_DATA
    if args.tokenizer is None: args.tokenizer=TOKENIZER
    try:
        validate_exact_inputs(args)
        train(args,manifest_validator=validate_pipeline_manifest,allowed_output_root=RUN_ROOT,
          checkpoint_metadata={'experimental_only':True,'training_scope':'redesigned LoeLM research pipeline only',
             'production_approval':False,'deployment_authorized':False,
             'rights_review_status':'approved manifest records; no independent legal conclusion'})
    except (OSError,UnicodeError,ValueError,RuntimeError,FileExistsError) as error:
        raise SystemExit(f'Redesigned experimental training refused/failed: {error}') from error

if __name__=='__main__':main()
