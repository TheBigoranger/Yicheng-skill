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
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swmotionstudy;

public static class ReadStudy {
    static Dictionary<string,IComponent2> Read(IModelDoc2 doc,string config,
            Dictionary<string,string> files,Dictionary<string,string> configurations,bool first) {
        if(doc.IGetActiveConfiguration().Name!=config) throw new Exception("Assembly configuration changed");
        var parts = new Dictionary<string,IComponent2>();
        foreach (IComponent2 c in (object[])((IAssemblyDoc)doc).GetComponents(false)) {
            if (c.IsSuppressed()) continue;
            var part = (IModelDoc2)c.GetModelDoc2();
            if (part == null || part.GetSaveFlag()) throw new Exception("Resolve and save referenced components");
            var id=c.Name2;
            var path=part.GetPathName();
            if(first) {
                files.Add(id,path);
                configurations.Add(id,c.ReferencedConfiguration);
            } else if(!files.ContainsKey(id) || files[id]!=path || configurations[id]!=c.ReferencedConfiguration)
                throw new Exception("Native instance changed: "+id);
            parts.Add(id,c);
        }
        if(parts.Count!=files.Count) throw new Exception("Missing native instance");
        return parts;
    }
    public static string Run(string file,string name) {
        var app = (ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        var doc = (IModelDoc2)app.ActiveDoc;
        if (doc == null || !String.Equals(doc.GetPathName(),file,StringComparison.OrdinalIgnoreCase) || doc.GetSaveFlag())
            throw new Exception("Check active saved assembly");
        var config=doc.IGetActiveConfiguration().Name;
        var files=new Dictionary<string,string>();
        var configurations=new Dictionary<string,string>();
        Read(doc,config,files,configurations,true);
        var manager = (IMotionStudyManager)doc.Extension.GetMotionStudyManager();
        var names = (string[])manager.GetMotionStudyNames();
        if (names == null || Array.IndexOf(names,name)<0) throw new Exception("Study not found");
        if(!doc.IsOpenedReadOnly()) throw new Exception("Reopen assembly read-only for sampling");
        var study=(IMotionStudy)manager.GetMotionStudy(name);
        var basis=System.Environment.GetEnvironmentVariable("CHECK_BASE");
        var moving=System.Environment.GetEnvironmentVariable("CHECK_MOVING");
        double[] times=Array.ConvertAll(System.Environment.GetEnvironmentVariable("CHECK_TIMES").Split(','),
            x=>double.Parse(x,System.Globalization.CultureInfo.InvariantCulture));
        if(!study.IsActive && !study.Activate()) throw new Exception("Cannot activate study");
        if(study.IsPlaying) throw new Exception("Stop playback before sampling");
        double initial=study.GetTime(), duration=study.GetDuration();
        if(times[0]<0 || times[2]>duration) throw new Exception("Study timestamps out of range");
        var poses=new double[3][];
        try {
            if(!study.SetTime(Math.Min(.125,duration/2))) {
                if(!study.Calculate()) throw new Exception("Cannot evaluate study");
                System.Threading.Thread.Sleep(800);
                var until=DateTime.Now.AddSeconds(120);
                while(study.IsPlaying && DateTime.Now<until) System.Threading.Thread.Sleep(300);
                if(study.IsPlaying) throw new Exception("Playback timeout");
            }
            for(int i=0;i<3;i++) {
                if(!study.SetTime(times[i]) || Math.Abs(study.GetTime()-times[i])>.001)
                    throw new Exception("Cannot seek native study");
                doc.GraphicsRedraw2();
                var parts=Read(doc,config,files,configurations,false);
                var body=(IMathTransform)parts[moving].GetTotalTransform(true);
                var frame=(IMathTransform)parts[basis].GetTotalTransform(true);
                poses[i]=(double[])body.IMultiply(frame.IInverse()).ArrayData;
            }
        } finally {
            if(!study.IsPlaying && !study.SetTime(initial)) throw new Exception("Cannot restore study time");
        }
        var codec=new JavaScriptSerializer {MaxJsonLength=Int32.MaxValue};
        return codec.Serialize(new {assembly=file,study=name,@base=basis,moving,native_s=times,
            configuration=config,instances=files,configurations,references=files.Values,seconds=duration,poses});
    }
}
"@
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
[ReadStudy]::Run($env:CHECK_ASM,$env:CHECK_STUDY)
