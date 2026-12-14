import subprocess, os, numpy as np, sys
from PIL import Image
W,H=1080,1920; base,out=sys.argv[1],sys.argv[2]
dec=subprocess.Popen(["ffmpeg","-v","error","-i",base,"-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
enc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-i",base,"-map","0:v","-map","1:a",
  "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-g","60","-c:a","copy","-movflags","+faststart","-shortest",out],stdin=subprocess.PIPE)
i=0
while True:
    b=dec.stdout.read(W*H*3)
    if len(b)<W*H*3: break
    f=f"frames/f{i:05d}.png"
    if os.path.exists(f):
        im=Image.frombytes("RGB",(W,H),b).convert("RGBA"); im.alpha_composite(Image.open(f).convert("RGBA")); b=im.convert("RGB").tobytes()
    enc.stdin.write(b); i+=1
enc.stdin.close(); enc.wait(); print("frames",i)
