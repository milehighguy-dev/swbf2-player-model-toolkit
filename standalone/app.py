"""Input/output desktop front end; all discovery is shared with the CLI."""
import os,queue,threading,traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,font as tkfont
from .workflow import guided_convert,read_settings,Cancelled

def choice_dialog(parent,question):
 """One modal list for a set of mutually exclusive options."""
 dialog=tk.Toplevel(parent);dialog.title('Choose an option');dialog.transient(parent);dialog.resizable(True,False)
 outer=ttk.Frame(dialog,padding=18);outer.pack(fill='both',expand=True)
 ttk.Label(outer,text=question['text'],wraplength=500,justify='left').pack(anchor='w',pady=(0,12))
 frame=ttk.Frame(outer);frame.pack(fill='both',expand=True)
 options=question['choices'];selected=next((i for i,c in enumerate(options) if c['value']==question.get('default')),0)
 listfont=tkfont.Font(family='Segoe UI',size=11)
 items=tk.Listbox(frame,height=min(10,len(options)),exportselection=False,font=listfont,activestyle='dotbox',selectmode='browse')
 items.grid(row=0,column=0,sticky='nsew');frame.columnconfigure(0,weight=1)
 if len(options)>10:
  scroll=ttk.Scrollbar(frame,orient='vertical',command=items.yview);scroll.grid(row=0,column=1,sticky='ns');items.configure(yscrollcommand=scroll.set)
 horizontal=ttk.Scrollbar(frame,orient='horizontal',command=items.xview);horizontal.grid(row=1,column=0,sticky='ew');items.configure(xscrollcommand=horizontal.set)
 for option in options:items.insert('end',option['label'])
 items.selection_set(selected);items.activate(selected);items.see(selected)
 result=None
 def accept(event=None):
  nonlocal result
  selection=items.curselection()
  if selection:result=options[selection[0]]['value'];dialog.destroy()
 def cancel(event=None):dialog.destroy()
 buttons=ttk.Frame(outer);buttons.pack(fill='x',pady=(14,0))
 cancel_button=ttk.Button(buttons,text='Cancel',command=cancel);cancel_button.pack(side='right')
 ttk.Button(buttons,text='Continue',command=accept).pack(side='right',padx=(0,8))
 dialog.bind('<Return>',lambda event:cancel() if dialog.focus_get()==cancel_button else accept());dialog.bind('<Escape>',cancel);items.bind('<Double-Button-1>',accept);dialog.protocol('WM_DELETE_WINDOW',cancel)
 dialog.update_idletasks();width=min(dialog.winfo_screenwidth()-80,max(420,dialog.winfo_reqwidth(),max(listfont.measure(option['label']) for option in options)+70));height=dialog.winfo_reqheight()
 x=parent.winfo_rootx()+max(0,(parent.winfo_width()-width)//2);y=parent.winfo_rooty()+max(0,(parent.winfo_height()-height)//2)
 dialog.geometry(f'{width}x{height}+{x}+{y}');dialog.grab_set();items.focus_set();parent.wait_window(dialog)
 return result

class Application:
 def __init__(self,window):
  self.window=window;self.events=queue.Queue();self.busy=False;self.result=None
  settings=read_settings()
  window.title('SWBF2 Player Model Toolkit');window.geometry('860x650');window.minsize(760,600)
  style=ttk.Style();style.theme_use('clam');style.configure('TLabel',font=('Segoe UI',10));style.configure('TButton',font=('Segoe UI',10),padding=7);style.configure('TEntry',padding=5);style.configure('Title.TLabel',font=('Segoe UI Semibold',21));style.configure('Sub.TLabel',foreground='#515a68')
  shell=ttk.Frame(window);shell.pack(fill='both',expand=True)
  canvas=tk.Canvas(shell,highlightthickness=0);scroll=ttk.Scrollbar(shell,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=scroll.set)
  scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
  outer=ttk.Frame(canvas,padding=24);content=canvas.create_window((0,0),window=outer,anchor='nw')
  outer.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
  canvas.bind('<Configure>',lambda e:canvas.itemconfigure(content,width=e.width))
  window.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units') if not isinstance(e.widget,ttk.Combobox) else None)
  ttk.Label(outer,text='Player Model Toolkit',style='Title.TLabel').pack(anchor='w')
  ttk.Label(outer,text='GOH · Jedi Academy · Bounty Hunter · KOTOR → Battlefront II',style='Sub.TLabel').pack(anchor='w',pady=(3,20))
  self.source=tk.StringVar();self.destination=tk.StringVar(value=settings.get('destination',str(Path.home()/'Documents/SWBF2 Ports')));self.base_name=tk.StringVar();self.model_name=tk.StringVar();self.texture_name=tk.StringVar();self.skeleton_name=tk.StringVar()
  self.textures=tk.StringVar();self.diffuse=tk.StringVar();self.profile=tk.StringVar(value='Automatic');self.height=tk.StringVar(value='Stock BF2 height');self.first_person=tk.StringVar(value='Automatic');self.native=tk.BooleanVar(value=True)
  self.hands=tk.StringVar(value='Ask when available')
  row=self.row(outer,'Input',self.source,self.choose_source)
  ttk.Button(row,text='Folder…',command=lambda:self.choose_folder(self.source)).pack(side='left',padx=(6,0))
  self.row(outer,'Output',self.destination,lambda:self.choose_folder(self.destination))
  row=ttk.Frame(outer);row.pack(fill='x',pady=4);ttk.Label(row,text='Base name',width=9).pack(side='left');ttk.Entry(row,textvariable=self.base_name).pack(side='left',fill='x',expand=True);ttk.Label(row,text=' Optional',style='Sub.TLabel').pack(side='left')
  ttk.Label(outer,text='Choose a model, a source folder, or a JKA ZIP/PK3. BF2 references and build tools are included. Textures and source dependencies are detected automatically.',style='Sub.TLabel',wraplength=790).pack(anchor='w',pady=(8,14))
  self.advanced=ttk.LabelFrame(outer,text='Advanced options',padding=10)
  self.toggle=ttk.Button(outer,text='Show advanced options',command=self.toggle_advanced);self.toggle.pack(anchor='w',pady=(0,10))
  self.row(self.advanced,'Texture folder',self.textures,lambda:self.choose_folder(self.textures))
  self.row(self.advanced,'Diffuse texture',self.diffuse,self.choose_diffuse)
  for label,variable in [('Model name',self.model_name),('Texture prefix',self.texture_name),('Skeleton name',self.skeleton_name)]:
   row=ttk.Frame(self.advanced);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=21).pack(side='left');ttk.Entry(row,textvariable=variable).pack(side='left',fill='x',expand=True)
  for label,variable,values in [
   ('Character height',self.height,['Stock BF2 height','Original source height']),
   ('GOH hands',self.hands,['Ask when available','Source default','Open','Closed']),
   ('Skeleton calibration',self.profile,['Automatic','goh_auto','goh','goh_large','goh_hondo_gl','goh_klatooinian','jka','jka_gran','swbh','kotor']),
   ('First-person arms',self.first_person,['Automatic','None','bone','rodian','gran','weequay','nikto','hondo','quarren','klatooinian'])]:
   row=ttk.Frame(self.advanced);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=21).pack(side='left');ttk.Combobox(row,textvariable=variable,state='readonly',values=values).pack(side='left',fill='x',expand=True)
  ttk.Checkbutton(self.advanced,text='Compile ready-to-use BF2 resources',variable=self.native).pack(anchor='w',pady=5)
  self.actions=ttk.Frame(outer);self.actions.pack(fill='x',pady=6)
  self.convert_button=ttk.Button(self.actions,text='Convert character',command=self.start);self.convert_button.pack(side='left')
  self.open_button=ttk.Button(self.actions,text='Open output folder',command=self.open_output,state='disabled');self.open_button.pack(side='left',padx=8)
  self.progress=ttk.Progressbar(outer,mode='indeterminate');self.progress.pack(fill='x',pady=(16,8))
  self.status=tk.StringVar(value='Ready. Choose your input and output to begin.')
  ttk.Label(outer,textvariable=self.status,wraplength=790).pack(anchor='w')
  ttk.Label(outer,text='If a choice is needed, you will be asked. Existing conversions are preserved.\nSource files and your installed game stay unchanged.',style='Sub.TLabel',wraplength=790).pack(anchor='w',pady=(10,0))
  help_row=ttk.Frame(outer);help_row.pack(fill='x',pady=(12,0))
  self.log_toggle=ttk.Button(help_row,text='Show details',command=self.toggle_log);self.log_toggle.pack(side='left')
  ttk.Button(help_row,text='Extraction tools…',command=self.show_extraction_tools).pack(side='left',padx=8)
  self.log=tk.Text(outer,height=8,bg='white',font=('Consolas',9),padx=10,pady=8,wrap='word',state='disabled')
  window.after(100,self.poll);window.protocol('WM_DELETE_WINDOW',self.close)

 def row(self,parent,label,variable,browse):
  row=ttk.Frame(parent);row.pack(fill='x',pady=4);ttk.Label(row,text=label,width=21 if parent is getattr(self,'advanced',None) else 9).pack(side='left')
  ttk.Entry(row,textvariable=variable).pack(side='left',fill='x',expand=True,padx=(0,8));ttk.Button(row,text='Browse…',command=browse).pack(side='left');return row

 def toggle_advanced(self):
  if self.advanced.winfo_manager():self.advanced.pack_forget();self.toggle.configure(text='Show advanced options');self.window.geometry('860x650')
  else:self.advanced.pack(fill='x',before=self.actions,pady=(0,8));self.toggle.configure(text='Hide advanced options');self.window.geometry('860x900')

 def toggle_log(self):
  if self.log.winfo_manager():self.log.pack_forget();self.log_toggle.configure(text='Show details')
  else:self.log.pack(fill='both',expand=True,pady=(8,0));self.log_toggle.configure(text='Hide details')

 def choose_source(self):
  path=filedialog.askopenfilename(parent=self.window,title='Choose a character model or JKA download',filetypes=[('Supported inputs','*.fbx *.glm *.bin *.mdl *.zip *.pk3'),('All files','*.*')])
  if path:self.source.set(path)

 def show_extraction_tools(self):
  from .extraction_tools import TOOLS,JKA_NOTE,open_tool
  if getattr(self,'tools_window',None) is not None and self.tools_window.winfo_exists():self.tools_window.lift();return
  dialog=tk.Toplevel(self.window);self.tools_window=dialog;dialog.title('Extraction tools');dialog.transient(self.window);dialog.geometry('810x720');dialog.minsize(700,580)
  outer=ttk.Frame(dialog,padding=18);outer.pack(fill='both',expand=True)
  ttk.Label(outer,text='Prepare your source files',font=('Segoe UI Semibold',16)).pack(anchor='w')
  ttk.Label(outer,text='These links open the project or download pages. Extraction is a separate step; this app does not install or run these tools.',wraplength=740,style='Sub.TLabel').pack(anchor='w',pady=(5,10))
  canvas=tk.Canvas(outer,highlightthickness=0);scroll=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
  content=ttk.Frame(canvas);item=canvas.create_window((0,0),window=content,anchor='nw')
  content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
  canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
  labels=[]
  def visit(url):
   try:
    if not open_tool(url):messagebox.showinfo('Open project','Open this link in your browser:\n'+url,parent=dialog)
   except Exception as exc:messagebox.showerror('Could not open browser',str(exc),parent=dialog)
  for tool in TOOLS:
   frame=ttk.LabelFrame(content,text=tool['game'],padding=10);frame.pack(fill='x',pady=(0,10))
   row=ttk.Frame(frame);row.pack(fill='x');ttk.Label(row,text=tool['name'],font=('Segoe UI Semibold',11)).pack(side='left');ttk.Button(row,text=tool.get('button','Open GitHub'),command=lambda url=tool['url']:visit(url)).pack(side='right')
   label=ttk.Label(frame,text=tool['description'],wraplength=690,justify='left');label.pack(anchor='w',fill='x',pady=(6,0));labels.append(label)
  note=ttk.Label(content,text=JKA_NOTE,wraplength=710,justify='left');note.pack(anchor='w',fill='x',pady=(2,8))
  def resize(e):
   width=max(300,e.width-28)
   for label in labels:label.configure(wraplength=width)
   note.configure(wraplength=width)
  content.bind('<Configure>',resize,add='+')

 def choose_diffuse(self):
  path=filedialog.askopenfilename(parent=self.window,title='Choose an appearance texture',filetypes=[('Diffuse textures','*.tpc *.tga *.png *.dds *.jpg')])
  if path:self.diffuse.set(path)

 def choose_folder(self,variable):
  path=filedialog.askdirectory(parent=self.window,initialdir=variable.get() or None)
  if path:variable.set(path)

 def append(self,text):
  self.log.configure(state='normal');self.log.insert('end',str(text)+'\n');self.log.see('end');self.log.configure(state='disabled')

 def question(self,q):
  event=threading.Event();response={};self.events.put(('question',(q,event,response)));event.wait();return response.get('answer')

 def start(self):
  if self.busy:return
  source=self.source.get().strip();dest=self.destination.get().strip()
  if not source or not Path(source).exists():messagebox.showerror('Choose an input','Choose a supported character model, source folder, or JKA download.',parent=self.window);return
  if not dest:messagebox.showerror('Choose an output','Choose where to save the conversion.',parent=self.window);return
  options={'height_mode':'stock' if self.height.get()=='Stock BF2 height' else 'original','first_person_profile':'auto' if self.first_person.get()=='Automatic' else self.first_person.get().lower()}
  options['hand_pose']={'Ask when available':'ask','Source default':'source','Open':'open','Closed':'closed'}[self.hands.get()]
  if self.textures.get():options['texture_root']=self.textures.get()
  if self.diffuse.get():options['diffuse_override']=self.diffuse.get()
  if self.profile.get()!='Automatic':options['calibration_profile']=self.profile.get()
  for field in ('model_name','texture_name','skeleton_name'):
   if getattr(self,field).get().strip():options[field]=getattr(self,field).get().strip()
  if self.base_name.get().strip():options['key']=self.base_name.get().strip()
  native=None if self.native.get() else False
  self.busy=True;self.result=None;self.convert_button.configure(state='disabled');self.open_button.configure(state='disabled');self.progress.start(12);self.status.set('Finding tools and source files…');self.append('Input: '+source)
  def run():
   try:
    report=guided_convert(source,dest,compile_native=native,question=self.question,log=lambda s:self.events.put(('log',s)),**options)
    self.events.put(('done',report))
   except Cancelled as exc:self.events.put(('cancelled',str(exc)))
   except Exception as exc:self.events.put(('error',(str(exc),traceback.format_exc())))
  threading.Thread(target=run,daemon=True).start()

 def poll(self):
  try:
   while True:
    kind,value=self.events.get_nowait()
    if kind=='log':self.status.set(value);self.append(value)
    elif kind=='question':
     q,event,response=value;self.status.set('Waiting for your choice…')
     try:
      if q['kind']=='yes_no':answer=messagebox.askyesnocancel('A quick choice',q['text'],parent=self.window,default='yes' if q['default'] else 'no')
      elif q['kind']=='choice':answer=choice_dialog(self.window,q)
      elif q['kind']=='directory':answer=filedialog.askdirectory(parent=self.window,title=q['text']) or None
      else:answer=filedialog.askopenfilename(parent=self.window,title=q['text']) or None
      response['answer']=answer
     finally:event.set()
    else:
     self.busy=False;self.progress.stop();self.convert_button.configure(state='normal')
     if kind=='done':
      self.result=Path(value['output']);self.open_button.configure(state='normal');self.status.set('Conversion complete. Saved to '+str(self.result));self.append(value['lowrezMode'])
     elif kind=='cancelled':self.status.set(value);self.append(value)
     else:
      text,trace=value;self.status.set('Conversion stopped. '+text);self.append(trace);messagebox.showerror('Conversion stopped',text,parent=self.window)
  except queue.Empty:pass
  self.window.after(100,self.poll)

 def open_output(self):
  if self.result and os.name=='nt':os.startfile(self.result)

 def close(self):
  if self.busy:messagebox.showinfo('Conversion in progress','Finish the current conversion or cancel its question before closing.',parent=self.window);return
  self.window.destroy()

def launch():
 window=tk.Tk();Application(window);window.mainloop()
