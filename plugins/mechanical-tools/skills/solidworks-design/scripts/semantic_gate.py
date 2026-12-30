"""Bind a host-verified independent review to exact inputs. No language inference."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_json(blob):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), 'duplicate JSON key')
        return obj
    def invalid(value):
        raise ValueError('non-finite JSON number: ' + value)
    return json.loads(blob, object_pairs_hook=unique, parse_constant=invalid)


def snapshot(folder, stage):
    docs = {'design': ('proposal', 'criteria'), 'print': ('print',)}[stage]
    blobs = {name: (folder/name).read_bytes() for name in ('request.txt', *(d+'.json' for d in docs))}
    request = blobs['request.txt'].decode('utf-8-sig')
    require(request.strip(), 'empty request.txt')
    values = {d: load_json(blobs[d+'.json']) for d in docs}
    require(all(isinstance(obj, dict) for obj in values.values()), 'expected JSON objects')
    if stage == 'design':
        names = values['proposal'].get('drawings', [])
        require(isinstance(names, list), 'expected drawing list')
        for name in names:
            require(isinstance(name, str) and re.fullmatch(r'[\w .()-]+\.(?:png|jpe?g|webp|svg|pdf)', name, re.I)
                    and not (folder/name).is_symlink(), 'invalid local drawing name')
            blobs[name] = (folder/name).read_bytes()
    hashes = {k:sha256(v).hexdigest() for k,v in blobs.items()}
    token = sha256(json.dumps([stage, hashes], sort_keys=True).encode()).hexdigest()
    return token, request, values


def fingerprint(folder, stage):
    return snapshot(folder, stage)[0]


def check_pointer(obj, path):
    require(isinstance(path, str) and path.startswith('/') and path.count('/') >= 2,
            'cite a specific JSON field')
    for field in path[1:].split('/'):
        require(not re.search(r'~(?![01])', field), 'invalid JSON pointer escape')
        key = field.replace('~1','/').replace('~0','~')
        if isinstance(obj, list):
            require(re.fullmatch(r'0|[1-9][0-9]*', key) and int(key) < len(obj), 'bad list index: '+path)
            obj = obj[int(key)]
        else:
            require(isinstance(obj, dict) and key in obj, 'missing reviewed field: '+path)
            obj = obj[key]


def validate(folder, stage):
    token, request, docs = snapshot(folder, stage)
    path = folder/'semantic.json'
    require(path.is_file() and not path.is_symlink(), 'independent semantic.json required')
    record = load_json(path.read_bytes())
    require(isinstance(record, dict) and set(record) == {
        'candidate_sha256','author','reviewer','status','findings','coverage'}, 'invalid semantic.json fields')
    require(record['candidate_sha256'] == token, 'stale semantic.json, review current inputs')
    require(record['status'] == 'pass' and record['findings'] == [], 'unresolved independent review')
    ids = [record[k] for k in ('author','reviewer')]
    require(all(isinstance(v, str) and v and v == v.strip() and v.isprintable() for v in ids)
            and ids[0].casefold() != ids[1].casefold(), 'distinct author and independent reviewer required')
    expected = {str(i) for i,line in enumerate(request.splitlines(),1) if line.strip()}
    rows = record['coverage']
    require(isinstance(rows,dict) and rows.keys() == expected, 'cover every nonblank original line')
    mapped = False
    for row in rows.values():
        require(isinstance(row,dict) and set(row)=={'fields','note'} and
                isinstance(row['note'],str) and row['note'].strip() and isinstance(row['fields'],list),
                'explain each mapping or exclusion')
        for field in row['fields']:
            check_pointer(docs, field)
            mapped = True
    require(mapped, 'no reviewed parameters')
    return record


def handoff(folder,stage,token,review_sha,author,reviewer,*,signed=None):
    """Check the values forwarded independently by the host, never infer them from local files."""
    record=validate(folder,stage)
    require((token,author,reviewer)==(record['candidate_sha256'],record['author'],record['reviewer']),
            'wrong candidate or agent IDs, restore the original handoff')
    require(sha256((folder/'semantic.json').read_bytes()).hexdigest()==review_sha,
            'review changed, obtain the original independent review')
    receipt=folder/'approval.json'
    if signed is not None or (stage=='design' and receipt.exists()):
        require(stage=='design' and signed and receipt.is_file() and not receipt.is_symlink()
                and sha256(receipt.read_bytes()).hexdigest()==signed,
                'supply the original design --signed digest, never regenerate it')
    return token


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('design','print'))
    parser.add_argument('folder',type=Path)
    parser.add_argument('--handoff',nargs=4,metavar=('INPUT_SHA','REVIEW_SHA','AUTHOR','REVIEWER'),
                        help='validate the four original values from the host')
    parser.add_argument('--signed',help='original approval_sha256, for signed design handoffs only')
    args = parser.parse_args()
    if args.signed is not None and not args.handoff:
        parser.error('--signed requires --handoff')
    try:
        print(handoff(args.folder,args.stage,*args.handoff,signed=args.signed) if args.handoff
              else fingerprint(args.folder,args.stage))
    except (OSError,ValueError,TypeError) as exc:
        parser.error(str(exc))
