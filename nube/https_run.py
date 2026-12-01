# Corre un script cambiando las URL http:// por https:// (este entorno solo sale por HTTPS).
import runpy, sys, os, urllib.request
_open = urllib.request.urlopen
def urlopen(req, *a, **k):
    if isinstance(req, str):
        req = req.replace("http://", "https://", 1)
    elif req.full_url.startswith("http://"):
        req.full_url = "https://" + req.full_url[7:]
    return _open(req, *a, **k)
urllib.request.urlopen = urlopen
script = sys.argv[1]; sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
runpy.run_path(script, run_name="__main__")
