import io
import pathlib
import sys
import tokenize

SKIP = {'.git', 'vendor', 'research', '_research', 'archive', 'plugins'}


def check_file(p):
    errors = []
    try:
        with open(p, 'rb') as f:
            for tok in tokenize.tokenize(f.readline):
                if tok.type == tokenize.COMMENT and not (tok.start[0] == 1 and tok.string.startswith('#!')):
                    errors.append(f'{p}:{tok.start[0]}: comment found: {tok.string[:80]}')
    except (tokenize.TokenError, SyntaxError, UnicodeDecodeError) as e:
        errors.append(f'{p}: unreadable: {e}')
    return errors


def main(roots):
    found = []
    for root in roots or ['.']:
        base = pathlib.Path(root)
        files = [base] if base.is_file() else sorted(base.rglob('*.py'))
        for p in files:
            if any(part in SKIP for part in p.parts):
                continue
            found.extend(check_file(p))
    if found:
        print('\n'.join(found))
        return 1
    print('Zero-comment check passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
