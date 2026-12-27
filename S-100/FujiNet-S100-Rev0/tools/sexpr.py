"""Minimal KiCad S-expression reader/writer used by the generator scripts.

Atoms are str; quoted strings are Q instances (a str subclass) so they are
written back quoted.  Lists are Python lists.
"""


class Q(str):
    """A quoted string atom."""


def parse(text):
    stack, cur, idx, num = [], [], 0, len(text)
    while idx < num:
        cval = text[idx]
        if cval == '(':
            stack.append(cur); cur = []; idx += 1
        elif cval == ')':
            done = cur; cur = stack.pop(); cur.append(done); idx += 1
        elif cval.isspace():
            idx += 1
        elif cval == '"':
            jdx = idx + 1; buf = []
            while text[jdx] != '"':
                if text[jdx] == '\\':
                    buf.append(text[jdx:jdx + 2]); jdx += 2
                else:
                    buf.append(text[jdx]); jdx += 1
            cur.append(Q(''.join(buf))); idx = jdx + 1
        else:
            jdx = idx
            while jdx < num and not text[jdx].isspace() and text[jdx] not in '()':
                jdx += 1
            cur.append(text[idx:jdx]); idx = jdx
    assert not stack
    return cur[0]


def q(sval):
    return Q(sval)


def _atom(first):
    if isinstance(first, Q):
        return '"' + first.replace('"', '\\"') + '"' if '\\' not in first else '"' + first + '"'
    if isinstance(first, float):
        sval = ('%.4f' % first).rstrip('0').rstrip('.')
        return '0' if sval in ('-0', '') else sval
    return str(first)


def dump(elem, ind=0):
    """KiCad-style: lists of only atoms on one line, others broken with tabs."""
    if not isinstance(elem, list):
        return _atom(elem)
    if all(not isinstance(xpos, list) for xpos in elem):
        return '(' + ' '.join(_atom(xpos) for xpos in elem) + ')'
    head = []
    kval = 0
    while kval < len(elem) and not isinstance(elem[kval], list):
        head.append(_atom(elem[kval])); kval += 1
    out = '(' + ' '.join(head)
    for xpos in elem[kval:]:
        out += '\n' + '\t' * (ind + 1) + dump(xpos, ind + 1)
    return out + '\n' + '\t' * ind + ')'


def find(elem, key):
    """First child list whose head is key."""
    for xpos in elem:
        if isinstance(xpos, list) and xpos and xpos[0] == key:
            return xpos
    return None


def findall(elem, key):
    return [xpos for xpos in elem if isinstance(xpos, list) and xpos and xpos[0] == key]
