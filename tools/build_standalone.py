"""Build the portable Windows app with its fixed BF2 reference bundle."""
from pathlib import Path
import subprocess,sys,os

ROOT=Path(__file__).resolve().parents[1]

def build():
 if os.name!='nt':raise SystemExit('Build the Windows app on Windows.')
 sys.path.insert(0,str(ROOT))
 from standalone.runtime import verify
 verify()
 from standalone.rig_families import verify as verify_families
 verify_families()
 data=['foot_support_profiles.json','wrist_bind_profiles.json','fpm_anatomical_reference.json']
 args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','SWBF2PlayerToolkit','--distpath',str(ROOT/'dist'),'--workpath',str(ROOT/'build/pyinstaller'),'--specpath',str(ROOT/'build')]
 for name in data:args.extend(['--add-data',str(ROOT/'porter'/name)+';porter'])
 args.extend(['--add-data',str(ROOT/'resources/bf2')+';resources/bf2'])
 args.extend(['--add-data',str(ROOT/'resources/rig_families')+';resources/rig_families'])
 args.append(str(ROOT/'toolkit.py'));subprocess.run(args,cwd=ROOT,check=True)
 print('Portable executable:',ROOT/'dist/SWBF2PlayerToolkit.exe')

if __name__=='__main__':build()
