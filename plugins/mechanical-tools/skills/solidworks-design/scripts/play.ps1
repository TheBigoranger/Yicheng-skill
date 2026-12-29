param([string]$Assembly)
$ErrorActionPreference = "Stop"
$clsid = [type]::GetTypeFromProgID("SldWorks.Application").GUID.ToString('B')
$exe = (Get-Item "Registry::HKEY_CLASSES_ROOT\CLSID\$clsid\LocalServer32").GetValue('').Trim('"')
$refs = foreach ($name in 'sldworks','swmotionstudy') {
    $dll = Join-Path (Split-Path $exe) "api\redist\SolidWorks.Interop.$name.dll"
    [void][Reflection.Assembly]::LoadFrom($dll)
    $dll
}
$refs += "System.Web.Extensions.dll"
Add-Type -ReferencedAssemblies $refs -TypeDefinition @"
using System;
using System.IO;
using System.Web.Script.Serialization;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swmotionstudy;

public static class Trial {
    [DllImport("ole32.dll")] static extern int GetRunningObjectTable(int zero,out System.Runtime.InteropServices.ComTypes.IRunningObjectTable rot);
    [DllImport("ole32.dll")] static extern int CreateBindCtx(int zero,out System.Runtime.InteropServices.ComTypes.IBindCtx ctx);
    public static ISldWorks Find(int pid) {
        System.Runtime.InteropServices.ComTypes.IRunningObjectTable rot;
        System.Runtime.InteropServices.ComTypes.IBindCtx ctx;
        System.Runtime.InteropServices.ComTypes.IEnumMoniker it;
        GetRunningObjectTable(0,out rot);
        CreateBindCtx(0,out ctx);
        rot.EnumRunning(out it);
        var entry=new System.Runtime.InteropServices.ComTypes.IMoniker[1];
        while(it.Next(1,entry,IntPtr.Zero)==0) {
            string key;
            try {entry[0].GetDisplayName(ctx,null,out key);} catch(COMException){continue;}
            if(!String.Equals(key,"SolidWorks_PID_"+pid,StringComparison.OrdinalIgnoreCase)) continue;
            object obj;
            rot.GetObject(entry[0],out obj);
            var sw=(ISldWorks)obj;
            if(sw.GetProcessID()==pid) return sw;
        }
        return null;
    }
    public class Command {
        public string input {get;set;}
        public double[] delta {get;set;}
        public bool probe {get;set;}
    }
    static Dictionary<string,double[]> Read(Dictionary<string,IComponent2> parts,Dictionary<string,string> configurations,string phase) {
        var poses=new Dictionary<string,double[]>();
        foreach(var pair in parts) {
            if(pair.Value.ReferencedConfiguration!=configurations[pair.Key]) throw new Exception("Component configuration changed: "+pair.Key);
            int status=pair.Value.GetConstrainedStatus();
            if(phase!="solved" && status!=2 && status!=3) throw new Exception("Unresolved constraints at "+phase+": "+pair.Key+" status "+status);
            poses.Add(pair.Key,(double[])pair.Value.GetTotalTransform(false).ArrayData);
        }
        return poses;
    }
    static bool Local(string folder,string path) {
        return !String.IsNullOrEmpty(path) && String.Equals(Path.GetDirectoryName(path),folder,StringComparison.OrdinalIgnoreCase);
    }
    public static string Run(int pid,string file,string json) {
        var codec=new JavaScriptSerializer { MaxJsonLength=Int32.MaxValue };
        var commands=codec.Deserialize<Command[]>(json);
        var app=Find(pid);
        if(app==null || app.GetDocumentCount()!=0) throw new Exception("Need an empty dedicated instance");
        var dir=Path.GetDirectoryName(file);
        try {
            int e=0,w=0;
            var doc=(IModelDoc2)app.OpenDoc6(file,2,3,"",ref e,ref w);
            if(doc==null || doc.GetPathName()!=file || !doc.IsOpenedReadOnly() || e!=0 || (w & ~32)!=0)
                throw new Exception("Cannot open clean read-only trial copy "+e+"/"+w);
            string exploded;
            var assembly=(IAssemblyDoc)doc;
            if(assembly.HasUnloadedComponents() || doc.Extension.IsExploded(out exploded))
                throw new Exception("Resolve the complete working assembly and collapse exploded views");
            var parts=new Dictionary<string,IComponent2>();
            var files=new Dictionary<string,string>();
            var configurations=new Dictionary<string,string>();
            var pinned=new List<string>();
            foreach(IComponent2 c in (object[])assembly.GetComponents(false)) {
                if(c.IsSuppressed()) continue;
                var part=(IModelDoc2)c.GetModelDoc2();
                if(part==null || !Local(dir,part.GetPathName())) throw new Exception("Use self-contained Pack and Go: "+c.Name2);
                files.Add(c.Name2,Path.GetFileName(part.GetPathName()));
                configurations.Add(c.Name2,c.ReferencedConfiguration);
                parts.Add(c.Name2,c);
                if(c.IsFixed() && c.GetParent()==null) pinned.Add(c.Name2);
            }
            var config=doc.IGetActiveConfiguration().Name;
            // NeedsRegen (32) is recoverable only if the active configuration rebuilds cleanly.
            if(!doc.ForceRebuild3(false) || doc.IGetActiveConfiguration().NeedsRebuild) throw new Exception("Rebuild failed");
            var status=new Dictionary<string,int>();
            foreach(var pair in parts) status.Add(pair.Key,pair.Value.GetConstrainedStatus());
            var initial=Read(parts,configurations,"initial");
            var math=(IMathUtility)app.GetMathUtility();
            var samples=new List<object>();
            foreach(var cmd in commands) {
                var actor=parts[cmd.input];
                if(pinned.Contains(cmd.input)) throw new Exception("Cannot exercise pinned component "+cmd.input);
                var start=initial[cmd.input];
                var delta=cmd.delta;
                var target=(double[])start.Clone();
                for(int i=0; i<3; i++) {
                    target[9+i]+=delta[9+i];
                    for(int j=0; j<3; j++) {
                        target[3*i+j]=0;
                        for(int k=0; k<3; k++) target[3*i+j]+=start[3*i+k]*delta[3*k+j];
                    }
                }
                var goal=(MathTransform)math.CreateTransform(target);
                bool ok=actor.SetTransformAndSolve3(goal,true);
                var solved=Read(parts,configurations,"solved");
                if(!doc.ForceRebuild3(false) || doc.IGetActiveConfiguration().Name!=config) throw new Exception("Trial rebuild or configuration changed");
                var rebuilt=Read(parts,configurations,"step "+(samples.Count+1));
                samples.Add(new {ok,solved,rebuilt,command=cmd});
                if(!ok)break;
            }
            return codec.Serialize(new {configuration=config,initial,files,configurations,status,@fixed=pinned,samples});
        } finally {
            bool isolated=true;
            foreach(IModelDoc2 d in (object[])app.GetDocuments()??new object[0])
                if(!Local(dir,d.GetPathName()))isolated=false;
            if(isolated) {
                app.CloseAllDocuments(true);
                if(app.GetDocumentCount()==0)app.ExitApp();
            } else throw new Exception("Unexpected documents in trial instance; inspect before closing");
        }
    }
}
"@
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$commands = [Console]::In.ReadToEnd()
$proc = Start-Process -FilePath $exe -WindowStyle Hidden -PassThru
foreach ($i in 1..120) {
    if ($proc.HasExited) {throw "Trial instance exited"}
    Start-Sleep -Seconds 2
    try { $active = [Trial]::Find($proc.Id) } catch { continue }
    if ($active) {
        [Trial]::Run($proc.Id,$Assembly,$commands)
        exit 0
    }
}
$proc.Refresh()
if (!$proc.HasExited -and $proc.MainWindowTitle -eq 'splash') {
    [void]$proc.CloseMainWindow()
}
throw "Trial not run: SolidWorks did not register process $($proc.Id)"
