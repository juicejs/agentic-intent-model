#!/usr/bin/env python3
"""Build the offline AIM 8.2 review exercise in a new directory."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from check import check
from requirement_impact import print_impact


def snapshot(*, proposed):
    root = (HERE / 'claims.aim.in').read_text(encoding='utf-8')
    child = (HERE / 'branch.aim.in').read_text(encoding='utf-8')
    files = {
        'AGENTS.md': '---\naim_version: "8.2"\n---\n',
        'aim/claims/claims.aim': root.format(limit='three' if proposed else 'five'),
    }
    for number in range(1, 501):
        branch = f'branch{number:03}'
        delegate = proposed and number == 317
        files[f'aim/claims/{branch}/claims.{branch}.aim'] = child.format(
            branch=branch,
            day='five' if number == 371 else 'two',
            assignment=f'- [invokes](aim:claims.{branch}#Operation:Decide)\n' if delegate else '',
            permission=f'- `claims.{branch}#Agent:Assistant`\n' if delegate else '',
        )
    return files


def write_snapshot(path, files):
    with ZipFile(path, 'x') as archive:
        for name, body in sorted(files.items()):
            # Fixed timestamps, platform and uncompressed bytes keep reruns reproducible.
            entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            archive.writestr(entry, body.encode('utf-8'))


def generate(output):
    before = snapshot(proposed=False)
    proposed = snapshot(proposed=True)
    old, _ = check(HERE, before)
    new, _ = check(HERE, proposed, previous=old)
    for label, model in [('before', old), ('proposed', new)]:
        if model.errors or model.notes:
            raise ValueError(f'Unexpected finding in {label}: {(model.errors or model.notes)[0]}')

    spec = (HERE.parent.parent / 'specification.md').read_bytes()
    if b'v8.2' not in spec.partition(b'\n')[0].split():
        raise ValueError('This exercise needs the AIM 8.2 specification. Use the matching repository revision.')

    output.mkdir(parents=True, exist_ok=False)
    write_snapshot(output / 'before.zip', before)
    write_snapshot(output / 'proposed.zip', proposed)
    (output / 'specification.md').write_bytes(spec)
    (output / 'REVIEW.md').write_bytes((HERE / 'REVIEW.md').read_bytes())
    for filename, details in [('impact.txt', False), ('impact-details.txt', True)]:
        report = StringIO()
        with redirect_stdout(report):
            print_impact(new.requirement_impact, details)
        (output / filename).write_bytes(report.getvalue().encode('utf-8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new folder to share with the reviewer')
    args = parser.parse_args()
    try:
        generate(args.output)
    except FileExistsError:
        parser.error(f'{args.output} already exists. Choose a new folder.')
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f'Review ready in {args.output}. Start with REVIEW.md.')
