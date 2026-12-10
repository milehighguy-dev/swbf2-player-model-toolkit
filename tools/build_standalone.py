"""Build the portable Windows executable; no game assets are bundled."""
from pathlib import Path
import subprocess,sys,os

ROOT=Path(__file__).resolve().parents[1]

def build():
 if os.name!='nt':raise SystemExit('Build the Windows app on Windows.')
 data=['foot_support_profiles.json','wrist_bind_profiles.json','fpm_anatomical_reference.json','source_hand_frames.json']
 args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','SWBF2PlayerToolkit','--distpath',str(ROOT/'dist'),'--workpath',str(ROOT/'build/pyinstaller'),'--specpath',str(ROOT/'build')]
 for name in data:args.extend(['--add-data',str(ROOT/'porter'/name)+';porter'])
 args.append(str(ROOT/'toolkit.py'));subprocess.run(args,cwd=ROOT,check=True)
 print('Portable executable:',ROOT/'dist/SWBF2PlayerToolkit.exe')

if __name__=='__main__':build()
