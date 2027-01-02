"""Local-only, dependency-free server for the standalone sparring scene."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent / 'webstudio'
FILES = {'arena.html','arena.js','fighter.js','combat.mjs','techniques.mjs','replay.mjs','view-camera.mjs','assets/replay.json','drape.js',
         'assets/hero.glb','assets/rival.glb'}
MIME = {'.html':'text/html;charset=utf-8','.mjs':'text/javascript',
        '.js':'text/javascript','.json':'application/json','.glb':'model/gltf-binary'}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host') != self.server.address:
            return self.send_error(403)
        name = urlsplit(self.path).path[1:] or 'arena.html'
        if name not in FILES and not (name.startswith('assets/three/') and name.endswith('.js') and all(
                part.isidentifier() for part in name[:-3].replace('.','/').split('/'))):
            return self.send_error(404)
        path = (ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            return self.send_error(404)
        data = path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', MIME[path.suffix])
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    from replay_data import build
    build(ROOT/'assets')
    port=int(sys.argv[1]) if len(sys.argv)>1 else 0
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as http:
        http.address='127.0.0.1:'+str(http.server_port)
        url='http://'+http.address+'/arena.html'
        print(url,flush=True)
        if '--no-open' not in sys.argv:
            webbrowser.open(url)
        http.serve_forever()
