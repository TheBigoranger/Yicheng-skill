$ErrorActionPreference = "Stop"
$clsid = [type]::GetTypeFromProgID("SldWorks.Application").GUID.ToString('B')
$exe = (Get-Item "Registry::HKEY_CLASSES_ROOT\CLSID\$clsid\LocalServer32").GetValue('').Trim('"')
$refs = foreach ($name in 'sldworks','swmotionstudy') {
    $dll = Join-Path (Split-Path $exe) "api\redist\SolidWorks.Interop.$name.dll"
    [void][Reflection.Assembly]::LoadFrom($dll)
    $dll
}
Add-Type -ReferencedAssemblies $refs -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swmotionstudy;

public static class ReadStudy {
    static double[] Sample(IModelDoc2 doc,IMotionStudy study,IComponent2 body,IComponent2 basis,double t) {
        if(!study.SetTime(t) || Math.Abs(study.GetTime()-t)>.001)
            throw new Exception("Cannot seek native study");
        doc.GraphicsRedraw2();
        var moving=(IMathTransform)body.GetTotalTransform(true);
        var frame=(IMathTransform)basis.GetTotalTransform(true);
        return (double[])moving.IMultiply(frame.IInverse()).ArrayData;
    }
    public static double Duration(string file, string name, out string[] paths, out double[][] poses) {
        var app = (ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        var doc = (IModelDoc2)app.ActiveDoc;
        if (doc == null || !String.Equals(doc.GetPathName(),file,StringComparison.OrdinalIgnoreCase) || doc.GetSaveFlag())
            throw new Exception("Check active saved assembly");
        var refs = new List<string>();
        var parts = new Dictionary<string,IComponent2>();
        foreach (IComponent2 c in (object[])((IAssemblyDoc)doc).GetComponents(false)) {
            if (c.IsSuppressed()) continue;
            var part = (IModelDoc2)c.GetModelDoc2();
            if (part == null || part.GetSaveFlag()) throw new Exception("Resolve and save referenced components");
            refs.Add(part.GetPathName());
            parts.Add(c.Name2,c);
        }
        paths = refs.ToArray();
        var manager = (IMotionStudyManager)doc.Extension.GetMotionStudyManager();
        var names = (string[])manager.GetMotionStudyNames();
        if (names == null || Array.IndexOf(names,name)<0) throw new Exception("Study not found");
        if(!doc.IsOpenedReadOnly()) throw new Exception("Reopen assembly read-only for sampling");
        var study=(IMotionStudy)manager.GetMotionStudy(name);
        var basis=parts[System.Environment.GetEnvironmentVariable("CHECK_BASE")];
        var moving=parts[System.Environment.GetEnvironmentVariable("CHECK_MOVING")];
        double[] times=Array.ConvertAll(System.Environment.GetEnvironmentVariable("CHECK_TIMES").Split(','),
            x=>double.Parse(x,System.Globalization.CultureInfo.InvariantCulture));
        if(!study.IsActive && !study.Activate()) throw new Exception("Cannot activate study");
        if(study.IsPlaying) throw new Exception("Stop playback before sampling");
        double initial=study.GetTime(), duration=study.GetDuration();
        if(times[0]<0 || times[2]>duration) throw new Exception("Study timestamps out of range");
        poses=new double[3][];
        try {
            if(!study.SetTime(Math.Min(.125,duration/2))) {
                if(!study.Calculate()) throw new Exception("Cannot evaluate study");
                System.Threading.Thread.Sleep(800);
                var until=DateTime.Now.AddSeconds(120);
                while(study.IsPlaying && DateTime.Now<until) System.Threading.Thread.Sleep(300);
                if(study.IsPlaying) throw new Exception("Playback timeout");
            }
            for(int i=0;i<3;i++) poses[i]=Sample(doc,study,moving,basis,times[i]);
        } finally {
            if(!study.IsPlaying && !study.SetTime(initial)) throw new Exception("Cannot restore study time");
        }
        return duration;
    }
}
"@
$paths = $null
$poses = $null
$duration = [ReadStudy]::Duration($env:CHECK_ASM,$env:CHECK_STUDY,[ref]$paths,[ref]$poses)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
@{seconds=$duration;references=$paths;poses=$poses} | ConvertTo-Json -Depth 5 -Compress
