"""Build a private file:// duel with embedded Three.js and both original rigs."""
from pathlib import Path
import base64
import json
import re

root = Path(__file__).resolve().parent
web = root / 'webstudio'
three = web / 'assets/three'
out = root / 'output/SwordDuelFootwork.html'


def encode(data):
    return base64.b64encode(data).decode('ascii')


def read(path):
    return path.read_text(encoding='utf8')


def build():
    from replay_data import build as build_replay
    build_replay(web / "assets")
    modules = {
        'three': three / 'build/three.module.min.js',
        'three-core': three / 'build/three.core.min.js',
        'three/addons/loaders/GLTFLoader.js': three / 'examples/jsm/loaders/GLTFLoader.js',
        'geometry-utils': three / 'examples/jsm/utils/BufferGeometryUtils.js',
    }
    local = ['combat.mjs', 'techniques.mjs', 'fighter.js', 'drape.js', 'replay.mjs', 'view-camera.mjs', 'arena.js']
    modules.update({name: web / name for name in local})
    imports = {}
    for name, path in modules.items():
        src = read(path).replace('./three.core.min.js', 'three-core').replace(
            '../utils/BufferGeometryUtils.js', 'geometry-utils')
        for key in local:
            src = src.replace('./' + key, key)
        if name == 'arena.js':
            src = src.replace("loader.loadAsync('/assets/'+name+'.glb')",
                              "loader.parseAsync(Uint8Array.from(atob($(name).textContent),c=>c.charCodeAt(0)).buffer,'')")
        if re.search(r"""from\s*['"]\.\.?/""", src):
            raise RuntimeError('Unresolved local import in ' + name)
        imports[name] = 'data:text/javascript;base64,' + encode(src.encode())
    page = read(web / 'arena.html')
    page = re.sub(r'<script type="importmap">.*?</script>',
                  '<script type="importmap">' + json.dumps({'imports': imports}) + '</script>', page)
    assets = ['<!--' + read(three / 'LICENSE') + '-->']
    for key in ('hero', 'rival'):
        model = (web / 'assets' / (key + '.glb')).read_bytes()
        assets.append(f'<script type="application/octet-stream" id="{key}">{encode(model)}</script>')
    replay = web / 'assets/replay.json'
    if replay.exists():
        assets.append('<script type="application/json" id="libraryTracks">' + read(replay).replace('</','<\\/') + '</script>')
    assets.append('<script type="module">import "arena.js"</script>')
    page = page.replace('<script type="module" src="./arena.js"></script>', ''.join(assets))
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding='utf8')


if __name__ == '__main__':
    build()
