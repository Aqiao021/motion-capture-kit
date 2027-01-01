"""Package a camera pass as a standalone offline viewer and a director's edit."""
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ANGLES = ('Master','Low','Crane','Shoulder','Arc','Reverse','Impact')
COUNT = 284


def timeline(cuts):
    if not cuts or cuts[0][0]!=0:
        raise ValueError('Start the edit at frame zero')
    frames = []
    for j,(start,name) in enumerate(cuts):
        stop = cuts[j+1][0]*2 if j+1<len(cuts) else COUNT
        if name not in ANGLES or not 0<=start*2<stop<=COUNT:
            raise ValueError('Invalid camera or cut time')
        frames.extend((name,i+1) for i in range(2*start,stop))
    return frames


def encode(src,folder,angle,sound):
    target = folder/(angle+'.mp4')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','60','-start_number','1',
                    '-i',str(src/'%04d.jpg'),'-i',str(sound),'-t','4.733333333',
                    '-c:v','libx264','-g','15','-crf','17','-preset','veryfast',
                    '-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','160k',
                    str(target)],check=True)
    return target


def assemble(source,folder,full=True):
    sounds = source/'Strike.wav'
    edit = timeline(json.loads((folder/'cuts.json').read_text()))
    with TemporaryDirectory(dir=folder) as tmp:
        for name,n in edit:
            f = '%04d.jpg'%n
            shutil.copyfile(folder/name/f,Path(tmp)/f)
        files = [encode(Path(tmp),folder,'Director',sounds)]
    if full:
        for name in ANGLES:
            files.append(encode(folder/name,folder,name,sounds))
        data = [base64.b64encode(f.read_bytes()).decode('ascii') for f in files]
        template = Path(__file__).with_name('angles.html').read_text(encoding='utf8')
        if (source/'kick.json').exists():
            template = template.replace('双棍对练','双剑对练')
            head,marks = template.split("[[24,'虚招']")
            template = head+"[[44,'接剑'],[80,'踢击'],[128,'反攻'],[194,'腾空'],[204,'下劈']]"+marks[marks.index('.forEach'):]
        (folder/'Angles.html').write_text(template.replace('/*CLIPS*/',json.dumps(data)),encoding='utf8')


if __name__=='__main__':
    assemble(Path(sys.argv[1]),Path(sys.argv[2]),'--edit-only' not in sys.argv)
