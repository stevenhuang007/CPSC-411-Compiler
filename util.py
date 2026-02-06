import sys
warning_count = 0

def error(s,line):
    print(f'error: {s} at or near line {line}', file=sys.stderr)
    sys.exit(1)

def warning(s,line):
    global warning_count
    warning_count += 1
    print(f'warning: {s} at or near line {line}', file=sys.stderr)

    if warning_count > 10:
        error('too many warnings', line)

def reset_warnings():
    global warning_count
    warning_count = 0