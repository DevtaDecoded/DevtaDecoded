import json,sys,os,subprocess
d,out=sys.argv[1:]
sb=json.load(open(d+'/storyboard.json'))
files=sorted([d+'/preview/'+f for f in os.listdir(d+'/preview')],key=os.path.getmtime)[-len(sb['scenes']):]
args=[]
for f in files: args+=['-i',f]
n=len(files)
lay="|".join(f"{(i%3)*768}_{(i//3)*432}" for i in range(n))
subprocess.run(['ffmpeg','-y','-loglevel','error',*args,'-filter_complex',f"xstack=inputs={n}:layout={lay}:fill=black",'-frames:v','1',out],check=True)
for s in sb['scenes']: print(s['index'],s['template'],s['env'],s['data'].get('character',s['data'].get('places','')),s['data'].get('variant',''))
