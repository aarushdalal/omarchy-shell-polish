"""Test only the visual lock view with inert signals; never invokes PAM or locks a session."""
from pathlib import Path
import os, shutil, subprocess, tempfile, unittest

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'reference/modern-lock/LockView.qml'
RESOLVER=ROOT/'reference/modern-lock/resolve-lock-background.sh'
RUNNER='/usr/lib/qt6/bin/qmltestrunner'

class BackgroundResolverTests(unittest.TestCase):
    def test_resolves_symlinked_theme_and_rejects_invalid_targets(self):
        with tempfile.TemporaryDirectory(prefix='lock-bg-resolve-') as name:
            root = Path(name)
            fake_home = root/'home/tester'
            state_dir = fake_home/'.local/state/omarchy/current'
            config_dir = fake_home/'.config/omarchy'
            external_themes = root/'external-storage/omarchy/themes/demo-theme/backgrounds'
            state_dir.mkdir(parents=True)
            config_dir.mkdir(parents=True)
            external_themes.mkdir(parents=True)

            # Minimal valid 1x1 PNG bytes
            png_bytes = (
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
                b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0'
                b'\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82'
            )
            bg_img = external_themes/'demo.png'
            bg_img.write_bytes(png_bytes)

            # Symlink ~/.config/omarchy/themes -> external-storage/omarchy/themes (outside ~/.config)
            (config_dir/'themes').symlink_to(root/'external-storage/omarchy/themes')
            current_link = state_dir/'background'
            current_link.symlink_to(config_dir/'themes/demo-theme/backgrounds/demo.png')

            env = dict(os.environ, HOME=str(fake_home), XDG_STATE_HOME=str(fake_home/'.local/state'), XDG_DATA_HOME=str(fake_home/'.local/share'), XDG_CONFIG_HOME=str(fake_home/'.config'))
            res = subprocess.run(['bash', str(RESOLVER), str(current_link)], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(res.stdout, str(bg_img.resolve()))

            # Reject non-image target even inside symlinked theme folder
            txt_file = external_themes/'notes.txt'
            txt_file.write_text('not an image')
            current_link.unlink()
            current_link.symlink_to(txt_file)
            res_txt = subprocess.run(['bash', str(RESOLVER), str(current_link)], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(res_txt.stdout, '')

            # Reject file outside allowed roots / home / symlinked themes
            outside = root/'outside/secret.png'
            outside.parent.mkdir(parents=True)
            outside.write_bytes(png_bytes)
            current_link.unlink()
            current_link.symlink_to(outside)
            res_out = subprocess.run(['bash', str(RESOLVER), str(current_link)], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(res_out.stdout, '')

@unittest.skipUnless(Path(RUNNER).is_file(), 'Qt Quick Test is required')
class MinimalLockView(unittest.TestCase):
    def test_masked_input_focus_busy_feedback_and_reduced_motion(self):
        with tempfile.TemporaryDirectory(prefix='minimal-lock-view-') as name:
            folder=Path(name);shutil.copy2(SOURCE,folder/'LockView.qml')
            commons=folder/'qs/Commons';commons.mkdir(parents=True)
            (commons/'qmldir').write_text('module qs.Commons\nsingleton Color 1.0 Color.qml\nsingleton Motion 1.0 Motion.qml\n')
            (commons/'Color.qml').write_text('''pragma Singleton
import QtQuick
QtObject {property color background:"#0b0c0f";property color foreground:"#dddddf";property color accent:"#509475";property var lock:({text:"#dddddf",placeholder:"#99999e",selection:"#606069",border:"#3a3a40",borderActive:"#b4b4bf",borderError:"#b77c7c",textError:"#d7a7a7"})}''')
            (commons/'Motion.qml').write_text('''pragma Singleton
import QtQuick
QtObject {property bool reducedMotion:false;property int entryDuration:220;property int standard:180;property real entryScaleStart:0.96;property real entryYOffset:12;property string activePreset:"tokyo";property int easeExpressive:Easing.OutBack;property real springOvershoot:1.1}''')
            qml='''import QtQuick
import QtTest
Item {
 id:host;width:1200;height:760
 property var current:null
 Component {id:factory;LockView {id:view;anchors.fill:parent;loadBackground:false;loadSystemStats:false;statsOverride:"CPU 7%   ·   RAM 42%   ·   Battery 80%";onPasswordTextEdited:function(value){view.passwordText=value}}}
 SignalSpy {id:submit;target:host.current;signalName:"submitPassword"}
 TestCase {
  name:"MinimalLockView";when:windowShown
  function test_visual_input_contract() {
   var view=createTemporaryObject(factory,host);verify(view!==null);host.current=view
   var field=findChild(view,"passwordField");verify(field!==null)
   var stats=findChild(view,"lock-system-stats");verify(stats!==null);verify(stats.text.indexOf("RAM 42%")>=0);verify(findChild(view,"lock-date").text.length>0)
   tryVerify(function(){return field.activeFocus});compare(field.echoMode,TextInput.Password);compare(field.maximumLength,1024)
   verify(field.passwordCharacter!=="");verify(field.Accessible.name.length>0)
   for(var c of "test")keyClick(c.toUpperCase().charCodeAt(0));compare(view.passwordText.length,4)
   keyClick(Qt.Key_Return);compare(submit.count,1)
   view.authenticatingPassword=true;verify(field.readOnly);keyClick(Qt.Key_Z);compare(view.passwordText.length,4);keyClick(Qt.Key_Return);compare(submit.count,1)
   view.authenticatingPassword=false;keyClick(Qt.Key_Escape);compare(view.passwordText,"")
   view.inputEnabled=false;verify(field.readOnly);keyClick(Qt.Key_Return);compare(submit.count,1)
   view.inputEnabled=true;view.forcePasswordFocus();tryVerify(function(){return field.activeFocus})
   view.failureMessage="Try again";wait(140);compare(field.background.border.color,Qt.color("#b77c7c"))
   view.failureMessage="";view.reducedMotion=true;compare(view.lockProgress,1)
   view.visible=false;view.visible=true;compare(view.lockProgress,1);tryVerify(function(){return field.activeFocus})
   host.width=480;host.height=360;wait(30);var p=field.mapToItem(host,0,0)
   verify(p.x>=0 && p.y>=0 && p.x+field.width<=host.width && p.y+field.height<=host.height)
   view.passwordText="";compare(field.text,"")
  }
 }
}'''
            (folder/'tst_lock.qml').write_text(qml)
            env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software')
            result=subprocess.run([RUNNER,'-input',str(folder/'tst_lock.qml'),'-import',str(folder)],env=env,capture_output=True,text=True,timeout=15)
            evidence=os.environ.get('DAEMONOS_LOCK_TEST_LOG')
            if evidence:Path(evidence).write_text(result.stdout+result.stderr)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertNotIn('TypeError',result.stdout+result.stderr)
            self.assertNotIn('ReferenceError',result.stdout+result.stderr)

    def test_wallpaper_loads_when_background_enabled(self):
        with tempfile.TemporaryDirectory(prefix='minimal-lock-bg-') as name:
            folder=Path(name);shutil.copy2(SOURCE,folder/'LockView.qml')
            commons=folder/'qs/Commons';commons.mkdir(parents=True)
            (commons/'qmldir').write_text('module qs.Commons\nsingleton Color 1.0 Color.qml\nsingleton Motion 1.0 Motion.qml\n')
            (commons/'Color.qml').write_text('''pragma Singleton
import QtQuick
QtObject {property color background:"#0b0c0f";property color foreground:"#dddddf";property color accent:"#509475";property var lock:({text:"#dddddf",placeholder:"#99999e",selection:"#606069",border:"#3a3a40",borderActive:"#b4b4bf",borderError:"#b77c7c",textError:"#d7a7a7"})}''')
            (commons/'Motion.qml').write_text('''pragma Singleton
import QtQuick
QtObject {property bool reducedMotion:false;property int entryDuration:220;property int standard:180;property real entryScaleStart:0.96;property real entryYOffset:12;property string activePreset:"tokyo";property int easeExpressive:Easing.OutBack;property real springOvershoot:1.1}''')
            img=folder/'bg.png'
            img.write_bytes(
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
                b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0'
                b'\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82'
            )
            qml=f'''import QtQuick
import QtTest
Item {{
 id:host;width:1200;height:760
 LockView {{id:view;anchors.fill:parent;backgroundPath:"{img}";backgroundVersion:1;loadBackground:true;loadSystemStats:false}}
 TestCase {{
  name:"LockWallpaperReady";when:windowShown
  function findImage(item) {{
   if(!item)return null
   if(item.toString().indexOf("QQuickImage")>=0)return item
   for(var i=0;i<item.children.length;i++){{var hit=findImage(item.children[i]);if(hit)return hit}}
   return null
  }}
  function test_wallpaper_ready() {{
   var image=findImage(view)
   verify(image!==null)
   tryVerify(function(){{return image.status===Image.Ready}},5000)
   compare(image.asynchronous,true)
   compare(image.cache,true)
   compare(image.sourceSize.width,1280)
  }}
 }}
}}'''
            (folder/'tst_bg.qml').write_text(qml)
            env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software')
            result=subprocess.run([RUNNER,'-input',str(folder/'tst_bg.qml'),'-import',str(folder)],env=env,capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertNotIn('TypeError',result.stdout+result.stderr)
            self.assertNotIn('ReferenceError',result.stdout+result.stderr)

if __name__=='__main__':unittest.main()
