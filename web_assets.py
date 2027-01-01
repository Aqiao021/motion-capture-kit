"""Prepare pinned Three.js modules once for the offline browser."""
from pathlib import Path
import base64
import hashlib
import io
import tarfile
import urllib.request

DEST = Path(__file__).resolve().parent/'webstudio'/'assets'/'three'
FILES = ['LICENSE','build/three.module.min.js','build/three.core.min.js']+[
    'examples/jsm/'+s+'.js' for s in ('controls/OrbitControls','loaders/GLTFLoader',
                                     'loaders/FBXLoader','loaders/OBJLoader','libs/fflate.module',
                                     'curves/NURBSCurve','curves/NURBSUtils','exporters/GLTFExporter','utils/BufferGeometryUtils')]
HASH = 'o+qycAMZrh+TsE01GqWUxUIKR1AL0S8pq7zDkYOQw8GqfX8b8VoCKYUoHbhiX5j+7hr8XsuHDVU6+gkQJQKg9w=='


def prepare():
    if all((DEST/name).exists() for name in FILES):
        return
    with urllib.request.urlopen('https://registry.npmjs.org/three/-/three-0.180.0.tgz',timeout=120) as r:
        raw = r.read(16000000)
    if base64.b64encode(hashlib.sha512(raw).digest()).decode()!=HASH:
        raise ValueError('Three.js 下载校验失败')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        for name in FILES:
            target = DEST/name
            target.parent.mkdir(exist_ok=True,parents=True)
            target.write_bytes(archive.extractfile('package/'+name).read())


if __name__=='__main__':
    prepare()
