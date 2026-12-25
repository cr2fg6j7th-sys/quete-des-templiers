import numpy as np, subprocess
SR=44100; BPM=116; b=60/BPM
N={'C4':261.63,'D4':293.66,'E4':329.63,'F4':349.23,'G4':392.0,'A4':440.0,'B4':493.88,'C5':523.25,'D5':587.33,'E5':659.25,'F5':698.46,'G5':783.99}
mel=[('E5',1),('E5',1),('E5',2),('E5',1),('E5',1),('E5',2),('E5',1),('G5',1),('C5',1.5),('D5',.5),('E5',4),
('F5',1),('F5',1),('F5',1.5),('F5',.5),('F5',1),('E5',1),('E5',1),('E5',.5),('E5',.5),('E5',1),('D5',1),('D5',1),('E5',1),('D5',2),('G5',2)]
mel2=mel[:11]+[('F5',1),('F5',1),('F5',1.5),('F5',.5),('F5',1),('E5',1),('E5',1),('E5',.5),('E5',.5),('G5',1),('G5',1),('F5',1),('D5',1),('C5',4)]
seq=mel+mel2
chords=['C','C','C','C','F','C','D','G','C','C','C','C','F','C','G','C']
CH={'C':['C4','E4','G4'],'F':['F4','A4','C5'],'G':['G4','B4','D5'],'D':['D4','F4','A4']}
tot=sum(d for _,d in seq)*b+2
out=np.zeros(int(tot*SR))
def bell(f,dur,amp):
    t=np.arange(int(min(dur+1.2,3)*SR))/SR
    s=sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r,a,k in [(1,1,3),(2,.45,5),(3.0,.2,8),(4.2,.12,11)])
    return amp*s*np.minimum(1,t*200)
t0=0
for n,d in seq:
    x=bell(N[n],d*b,.32); i=int(t0*SR); out[i:i+len(x)]+=x[:len(out)-i]; t0+=d*b
# accords doux (pad) + basse
for k,c in enumerate(chords):
    i=int(k*4*b*SR); L=int(4*b*SR); t=np.arange(L)/SR
    env=np.minimum(1,t/0.25)*np.minimum(1,(4*b-t)/0.3)
    pad=sum(np.sin(2*np.pi*N[x]/2*t)+.3*np.sin(2*np.pi*N[x]*t) for x in CH[c])*.035*env
    for beat in (0,2):
        bt=t-beat*b; m=bt>=0
        pad[m]+=.16*np.sin(2*np.pi*N[CH[c][0]]/4*bt[m])*np.exp(-bt[m]*3)
    out[i:i+L]+=pad[:len(out)-i]
# grelots sur chaque temps
rng=np.random.default_rng(1)
nb=int(sum(d for _,d in seq))
for k in range(nb):
    i=int(k*b*SR); L=int(.18*SR); t=np.arange(L)/SR
    nz=rng.standard_normal(L); nz=np.diff(np.concatenate([[0],nz]))  # passe-haut grossier
    g=nz*np.exp(-t*25)*(.05 if k%2 else .03)
    out[i:i+L]+=g[:len(out)-i]
out/=np.abs(out).max()*1.15
fade=int(1.5*SR); out[-fade:]*=np.linspace(1,0,fade)
raw=(out*32767).astype(np.int16).tobytes()
subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(SR),'-ac','1','-i','-','-af','aecho=0.8:0.7:60:0.25','-b:a','192k','musique/noel-vive-le-vent.mp3'],input=raw,check=True)
print(round(tot,1),'s')
