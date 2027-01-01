"""Trägt die Prüfsumme des Skripts in die Content-Security-Policy von index.html ein.
Nach jeder Änderung am Skript ausführen:  python3 tests/csp.py   (nur prüfen: --check)"""
import base64, hashlib, os, re, sys
P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'index.html')
def check():
    s = open(P, encoding='utf-8', newline='').read()
    body = re.findall(r'<script>(.*?)</script>', s, re.S)
    assert len(body) == 1, 'genau ein Skript erwartet'
    want = 'sha256-' + base64.b64encode(hashlib.sha256(body[0].encode()).digest()).decode()
    return s, want, f"'{want}'" in s
if __name__ == '__main__':
    s, want, ok = check()
    if '--check' in sys.argv: print('ok' if ok else 'Prüfsumme veraltet: python3 tests/csp.py ausführen'); sys.exit(0 if ok else 1)
    open(P, 'w', encoding='utf-8', newline='').write(re.sub(r"script-src 'sha256-[^']*'", lambda m: f"script-src '{want}'", s, count=1)); print('eingetragen:', want)
