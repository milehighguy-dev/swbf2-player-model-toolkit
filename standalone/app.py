"""Portable desktop front end. Conversion stays off the UI thread."""
import json,os,queue,threading,traceback,datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox

class Application:
 def __init__(self,window):
  self.window=window;self.events=queue.Queue();self.busy=False;self.result=None
  self.config=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SWBF2PlayerToolkit'/'settings.json'
  try:settings=json.loads(self.config.read_text())
  except (OSError,ValueError):settings={}
  window.title('SWBF2 Player Model Toolkit');window.geometry('840x765');window.minsize(730,645);window.configure(bg='#f3f4f6')
  style=ttk.Style();style.theme_use('clam');style.configure('TFrame',background='#f3f4f6');style.configure('TLabel',background='#f3f4f6',font=('Segoe UI',10));style.configure('TButton',font=('Segoe UI',10),padding=7);style.configure('TEntry',padding=5);style.configure('Title.TLabel',font=('Segoe UI Semibold',20));style.configure('Sub.TLabel',foreground='#515a68')
  outer=ttk.Frame(window,padding=24);outer.pack(fill='both',expand=True)
  ttk.Label(outer,text='Player Model Toolkit',style='Title.TLabel').pack(anchor='w')
  ttk.Label(outer,text='GOH · Jedi Academy · Bounty Hunter · KOTOR → Battlefront II',style='Sub.TLabel').pack(anchor='w',pady=(3,18))
  self.source=tk.StringVar();self.sdk=tk.StringVar(value=settings.get('sdk',self.find_sdk()));self.destination=tk.StringVar(value=settings.get('destination',str(Path.home()/'Documents'/'SWBF2 Ports')));self.textures=tk.StringVar();self.diffuse=tk.StringVar();self.profile=tk.StringVar(value='Automatic');self.height=tk.StringVar(value='Stock BF2 height');self.first_person=tk.StringVar(value='Automatic');self.native=tk.BooleanVar(value=True)
  self.row(outer,'Source character',self.source,self.choose_source)
  self.row(outer,'BF2 Mod Tools folder',self.sdk,lambda:self.choose_folder(self.sdk))
  self.row(outer,'Save conversions in',self.destination,lambda:self.choose_folder(self.destination))
  advanced=ttk.LabelFrame(outer,text='Optional',padding=10);advanced.pack(fill='x',pady=(10,12));self.row(advanced,'Texture folder',self.textures,lambda:self.choose_folder(self.textures))
  self.row(advanced,'Diffuse override',self.diffuse,self.choose_diffuse)
  hr=ttk.Frame(advanced);hr.pack(fill='x',pady=3);ttk.Label(hr,text='Character height',width=23).pack(side='left');ttk.Combobox(hr,textvariable=self.height,state='readonly',values=['Stock BF2 height','Original source height']).pack(side='left',fill='x',expand=True)
  pr=ttk.Frame(advanced);pr.pack(fill='x',pady=3);ttk.Label(pr,text='Skeleton calibration',width=23).pack(side='left');ttk.Combobox(pr,textvariable=self.profile,state='readonly',values=['Automatic','goh_auto','goh','goh_large','goh_hondo_gl','goh_klatooinian','jka','jka_gran','swbh','kotor']).pack(side='left',fill='x',expand=True)
  fp=ttk.Frame(advanced);fp.pack(fill='x',pady=3);ttk.Label(fp,text='First-person arms',width=23).pack(side='left');ttk.Combobox(fp,textvariable=self.first_person,state='readonly',values=['Automatic','None','bone','rodian','gran','weequay','nikto','hondo','quarren','klatooinian']).pack(side='left',fill='x',expand=True)
  ttk.Checkbutton(outer,text='Compile and check ready-to-use BF2 resources',variable=self.native).pack(anchor='w')
  ttk.Label(outer,text='Each conversion gets its own folder. Source files and your installed game stay unchanged.',style='Sub.TLabel',wraplength=730).pack(anchor='w',pady=(5,12))
  actions=ttk.Frame(outer);actions.pack(fill='x');self.convert_button=ttk.Button(actions,text='Convert character',command=self.start);self.convert_button.pack(side='left');self.open_button=ttk.Button(actions,text='Open output folder',command=self.open_output,state='disabled');self.open_button.pack(side='left',padx=8)
  self.progress=ttk.Progressbar(outer,mode='indeterminate');self.progress.pack(fill='x',pady=(15,8));self.status=tk.StringVar(value='Choose an original .fbx, .glm, .bin or .mdl character to begin.');ttk.Label(outer,textvariable=self.status,wraplength=730).pack(anchor='w')
  self.log=tk.Text(outer,height=8,bg='white',fg='#202b38',font=('Consolas',9),relief='solid',bd=1,padx=10,pady=8,wrap='word',state='disabled');self.log.pack(fill='both',expand=True,pady=(10,0));window.after(100,self.poll);window.protocol('WM_DELETE_WINDOW',self.close)

 @staticmethod
 def find_sdk():
  for p in [Path('C:/SWBF2_ModTools/BF2_ModTools'),Path('C:/BF2_ModTools')]:
   if (p/'assets/Animations/SoldierAnimationBank/human_0/basepose.msh').is_file():return str(p)
  return ''

 def row(self,parent,label,variable,browse):
  row=ttk.Frame(parent);row.pack(fill='x',pady=4);ttk.Label(row,text=label,width=23).pack(side='left');ttk.Entry(row,textvariable=variable).pack(side='left',fill='x',expand=True,padx=(0,8));ttk.Button(row,text='Browse…',command=browse).pack(side='left')

 def choose_source(self):
  path=filedialog.askopenfilename(title='Choose a character model or JKA download',filetypes=[('Supported models and JKA downloads','*.fbx *.glm *.bin *.mdl *.zip *.pk3'),('JKA downloaded ZIP/PK3','*.zip *.pk3'),('GOH binary FBX','*.fbx'),('Jedi Academy model','*.glm'),('Bounty Hunter character','*.bin'),('KOTOR I/II PC character','*.mdl')])
  if path:self.source.set(path)

 def choose_diffuse(self):
  path=filedialog.askopenfilename(title='KOTOR appearance diffuse texture',filetypes=[('Diffuse texture','*.tpc *.tga *.png *.dds *.jpg')])
  if path:self.diffuse.set(path)

 def choose_folder(self,variable):
  path=filedialog.askdirectory(initialdir=variable.get() or None)
  if path:variable.set(path)

 def append(self,text):
  self.log.configure(state='normal');self.log.insert('end',text+'\n');self.log.see('end');self.log.configure(state='disabled')

 def start(self):
  if self.busy:return
  source=Path(self.source.get());sdk=Path(self.sdk.get());dest=Path(self.destination.get())
  if not source.is_file() and not source.is_dir():messagebox.showerror('Choose a character','Choose a model, JKA ZIP/PK3, or an unpacked JKA folder.');return
  if not (sdk/'assets/Animations/SoldierAnimationBank/human_0/basepose.msh').is_file():messagebox.showerror('Choose BF2 Mod Tools','Choose the BF2_ModTools folder containing assets and ToolsFL.');return
  if not self.destination.get().strip():messagebox.showerror('Choose an output folder','Choose where to save the conversion.');return
  name=source.parent.name if source.stem.lower() in ('model','mesh') else source.stem;stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S');output=dest/(name+'_'+stamp)
  options={'height_mode':'stock' if self.height.get()=='Stock BF2 height' else 'original','first_person_profile':'auto' if self.first_person.get()=='Automatic' else self.first_person.get().lower()}
  if self.textures.get():options['texture_root']=self.textures.get()
  if self.diffuse.get():options['diffuse_override']=self.diffuse.get()
  if self.profile.get()!='Automatic':options['calibration_profile']=self.profile.get()
  native=self.native.get();self.busy=True;self.result=None;self.convert_button.configure(state='disabled');self.open_button.configure(state='disabled');self.progress.start(12);self.append('Converting '+source.name)
  def run():
   try:
    from .convert import convert
    report=convert(source,sdk,output,compile_native=native,log=lambda s:self.events.put(('log',s)),**options);self.events.put(('done',(output,report)))
   except Exception as exc:
    try:output.mkdir(parents=True,exist_ok=True);(output/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    except OSError:pass
    self.events.put(('error',(str(exc),output)))
  threading.Thread(target=run,daemon=True).start()
  try:self.config.parent.mkdir(parents=True,exist_ok=True);self.config.write_text(json.dumps(dict(sdk=str(sdk),destination=str(dest)),indent=2))
  except OSError:pass

 def poll(self):
  try:
   while True:
    kind,value=self.events.get_nowait()
    if kind=='log':self.status.set(value);self.append(value)
    else:
     self.busy=False;self.progress.stop();self.convert_button.configure(state='normal')
     if kind=='done':
      self.result,report=value;self.open_button.configure(state='normal');self.status.set('Conversion complete — '+str(report['highTriangles'])+' triangles, with full and low-detail skeletons.');self.append(report['lowrezMode'])
     else:
      text,path=value;self.result=path;self.open_button.configure(state='normal');self.status.set('Conversion stopped. Details are saved in error.txt.');self.append(text);messagebox.showerror('Conversion stopped',text)
  except queue.Empty:pass
  self.window.after(100,self.poll)

 def open_output(self):
  if self.result and os.name=='nt':os.startfile(self.result)

 def close(self):
  if self.busy:messagebox.showinfo('Conversion in progress','Let the current conversion finish before closing the application.');return
  self.window.destroy()

def launch():
 window=tk.Tk();Application(window);window.mainloop()
