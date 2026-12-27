"""Run in a directory with the extracted DirtyAudioChecker package and wixl on PATH."""
import subprocess, uuid
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement as add, ElementTree
name='Dirty Audio Release Checker'
root=Element('Wix',xmlns='http://schemas.microsoft.com/wix/2006/wi')
p=add(root,'Product',Id='*',Name=name,Manufacturer='Dirty Audio',Language='1033',Version='0.1.4',UpgradeCode='C3B481CF-FBC9-40A0-8FC3-AF9CCE724FC6')
add(p,'Package',InstallerVersion='500',Compressed='yes',InstallScope='perUser')
add(p,'Media',Id='1',Cabinet='audio.cab',EmbedCab='yes')
add(p,'Property',Id='ARPNOMODIFY',Value='1')
add(p,'MajorUpgrade',DowngradeErrorMessage='A newer version is already installed.')
add(p,'Icon',Id='Jessica.ico',SourceFile='DirtyAudioChecker/Jessica.ico')
add(p,'Property',Id='ARPPRODUCTICON',Value='Jessica.ico')
base=add(p,'Directory',Id='TARGETDIR',Name='SourceDir')
local=add(base,'Directory',Id='LocalAppDataFolder')
dest=add(local,'Directory',Id='INSTALLDIR',Name='DirtyAudioChecker')
menu=add(base,'Directory',Id='ProgramMenuFolder')
feature=add(p,'Feature',Id='Main',Title=name,Level='1')
def component(node,key):
    code=str(uuid.uuid5(uuid.UUID(p.get('UpgradeCode')),key)).upper()
    tag='C'+code.replace('-','')
    add(feature,'ComponentRef',Id=tag)
    return add(node,'Component',Id=tag,Guid=code,Win64='yes')
dirs={Path('DirtyAudioChecker'):dest}
for i,path in enumerate(sorted(Path('DirtyAudioChecker').rglob('*'))):
    parent=dirs[path.parent]
    if path.is_dir():
        dirs[path]=add(parent,'Directory',Id='D'+str(i),Name=path.name)
    else:
        c=component(parent,str(path))
        file_id = 'LaunchScript' if path.name == 'Start Windows.cmd' else 'F'+str(i)
        add(c,'File',Id=file_id,Name=path.name,Source=str(path),KeyPath='yes')
c=component(menu,'menu')
add(c,'Shortcut',Id='Launch',Name=name,Target='[#LaunchScript]',WorkingDirectory='INSTALLDIR',Icon='Jessica.ico',IconIndex='0')
add(c,'RegistryValue',Root='HKCU',Key=r'Software\DirtyAudio\ReleaseChecker',Name='Installed',Type='integer',Value='1',KeyPath='yes')
ElementTree(root).write('checker.wxs',encoding='utf-8',xml_declaration=True)
subprocess.run(['wixl','-a','x64','-o','DirtyAudioChecker-Setup-x64.msi','checker.wxs'],check=True)
