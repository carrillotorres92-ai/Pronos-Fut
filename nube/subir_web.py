# Ejecuta publicar_web.py con la llave publicable en "apikey"; el proxy pone la service_role en Authorization.
import os, runpy, sys, requests
PK = os.environ["PK"]
_post = requests.post
def post(url, *a, headers=None, **k):
    headers = dict(headers or {}); headers["apikey"] = PK
    return _post(url, *a, headers=headers, **k)
requests.post = post
script = sys.argv[1]; sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(script))
runpy.run_path(script, run_name="__main__")
