// Works on copies in its own hidden SolidWorks. Called by solidworks.py, which gives a plan as JSON and reads a report as JSON.
using System;using System.IO;using System.Linq;using System.Diagnostics;using System.Globalization;using System.Collections.Generic;
using System.Runtime.InteropServices;using System.Runtime.InteropServices.ComTypes;using System.Web.Script.Serialization;
using SolidWorks.Interop.sldworks;
class SwRelease{
 [DllImport("ole32.dll")]static extern int GetRunningObjectTable(int r,out IRunningObjectTable rot);
 [DllImport("ole32.dll")]static extern int CreateBindCtx(int r,out IBindCtx ctx);
 static ISldWorks sw;static readonly Stopwatch clock=Stopwatch.StartNew();
 static void Log(string s){Console.WriteLine("["+clock.Elapsed.TotalSeconds.ToString("F0")+"s] "+s);Console.Out.Flush();}
 static void Need(bool ok,string s){if(!ok)throw new Exception(s);}
 // The process id in the running object table tells this SolidWorks from the ones of other people.
 static ISldWorks Find(int pid){
  IRunningObjectTable rot;GetRunningObjectTable(0,out rot);IEnumMoniker all;rot.EnumRunning(out all);IBindCtx ctx;CreateBindCtx(0,out ctx);var a=new IMoniker[1];
  while(all.Next(1,a,IntPtr.Zero)==0){string n;try{a[0].GetDisplayName(ctx,null,out n);}catch{continue;}
   if(n.IndexOf("solidworks_pid_",StringComparison.OrdinalIgnoreCase)<0||!n.EndsWith("_"+pid))continue;
   object app;rot.GetObject(a[0],out app);return ((ISldWorks)app).GetProcessID()==pid?(ISldWorks)app:null;}
  return null;
 }
 static IBody2[] Bodies(IModelDoc2 m){return ((object[])((IPartDoc)m).GetBodies2(0,false)??new object[0]).Cast<IBody2>().OrderBy(b=>b.Name).ToArray();}
 static readonly HashSet<string> ours=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
 static IModelDoc2 Open(string p){int e=0,w=0;var m=(IModelDoc2)sw.OpenDoc6(p,1,1,"",ref e,ref w);Need(m!=null,"cannot open "+Path.GetFileName(p)+", error "+e);ours.Add(m.GetPathName());return m;}
 static double[] Measure(IBody2 b){   // box in mm, volume in mm3, area in cm2, number of faces
  var q=new List<double>();
  for(int i=0;i<6;i++){int j=i%3,s=i<3?-1:1;double x,y,z;b.GetExtremePoint(j==0?s:0,j==1?s:0,j==2?s:0,out x,out y,out z);q.Add(new[]{x,y,z}[j]*1000);}
  var p=(double[])b.GetMassProperties(1);q.Add(p[3]*1e9);q.Add(p[4]*1e4);q.Add(b.GetFaceCount());return q.ToArray();
 }
 static IEnumerable<IFeature> Features(IModelDoc2 m){for(var f=(IFeature)m.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature())yield return f;}
 static string[] Equations(IModelDoc2 m){var q=(IEquationMgr)m.GetEquationMgr();return Enumerable.Range(0,q.GetCount()).Select(i=>q.Equation[i]+(q.GlobalVariable[i]?" [global]":"")).ToArray();}
 static string[] Raw(IModelDoc2 m){var q=(IEquationMgr)m.GetEquationMgr();return Enumerable.Range(0,q.GetCount()).Select(i=>q.Equation[i]).ToArray();}
 static string[] Tree(IModelDoc2 m){return Equations(m).Concat(Features(m).Where(f=>!f.GetTypeName2().Contains("Folder")).Select(f=>f.Name+" "+f.GetTypeName2())).ToArray();}
 static object Describe(IModelDoc2 m,string file){return new Dictionary<string,object>{
  {"versions",((object[])sw.VersionHistory(file)).Cast<string>().ToArray()},{"equations",Equations(m)},
  {"features",Features(m).Select(f=>f.Name+" | "+f.GetTypeName2()).ToArray()},{"bodies",Bodies(m).ToDictionary(b=>b.Name,b=>Measure(b))}};}
 static IModelDoc2 Show(IModelDoc2 m){int e=0;Need(Object.ReferenceEquals(sw.ActivateDoc3(m.GetTitle(),false,1,ref e),m),"activate "+m.GetTitle());return m;}
 // size is "Name=12.5,Other=3": numbers are mm, unless the variable had no unit
 static Dictionary<string,IBody2> Set(IModelDoc2 m,string size,string[] saved){
  var eq=(IEquationMgr)Show(m).GetEquationMgr();eq.AutomaticRebuild=false;
  for(int i=0;i<saved.Length;i++)if(eq.Equation[i]!=saved[i])eq.Equation[i]=saved[i];  // each size starts from the saved one
  foreach(var kv in size.Split(',').Where(t=>t.Contains("="))){
   var t=kv.Split('=');int k=Enumerable.Range(0,eq.GetCount()).Single(i=>eq.Equation[i].TrimStart().StartsWith("\""+t[0].Trim()+"\""));
   bool unit=eq.Equation[k].Split('=')[1].Trim().Any(char.IsLetter);eq.Equation[k]="\""+t[0].Trim()+"\" = "+t[1].Trim()+(unit?"mm":"");
  }
  eq.EvaluateAll();m.ForceRebuild3(false);
  foreach(var f in Features(m)){bool w;int e=f.GetErrorCode2(out w);Need(e==0,"rebuild error "+e+" in "+f.Name);}
  foreach(var b in Bodies(m))Need(b.Check2()==0,"invalid body "+b.Name);
  return Bodies(m).ToDictionary(b=>b.Name);
 }
 static double Overlap(IBody2 a,IBody2 b){int e;var r=(object[])((IBody2)a.Copy()).Operations2(15901,(Body2)b.Copy(),out e);
  return r==null?0:r.Cast<IBody2>().Sum(q=>((double[])q.GetMassProperties(1))[3]*1e9);}
 static void Tidy(IModelDoc2 m,Dictionary<string,object> plan){
  foreach(var kv in (Dictionary<string,object>)plan["bodies"]){var b=Bodies(m).SingleOrDefault(q=>q.Name==kv.Key);Need(b!=null,"no body "+kv.Key);string n=(string)kv.Value;b.Name=n;Need(b.Name==n,"body name "+n);}
  foreach(object[] g in ((System.Collections.IEnumerable)plan["folders"]).Cast<System.Collections.IEnumerable>().Select(q=>q.Cast<object>().ToArray())){
   var all=Features(m).ToList();int i=all.FindIndex(f=>f.Name==(string)g[1]),j=all.FindIndex(f=>f.Name==(string)g[2]);Need(i>=0&&j>=i,"folder "+g[0]+": no such features, or in the wrong order");
   m.ClearSelection2(true);foreach(var f in all.Skip(i).Take(j-i+1))if(f.GetTypeName2()!="ProfileFeature")Need(f.Select2(true,0),"select "+f.Name);
   var d=(IFeature)m.FeatureManager.InsertFeatureTreeFolder2(2);Need(d!=null,"folder "+g[0]);d.Name=(string)g[0];
  }
  m.ClearSelection2(true);
 }
 static object Save2025(IModelDoc2 m,Dictionary<string,object> plan){
  string target=(string)plan["target"];object no,warn;m.Extension.CheckVersionCompatibility(2,2,out no,out warn);
  Need(((object[])no??new object[0]).Length==0,"features that SolidWorks 2025 does not know: "+String.Join("; ",((object[])no??new object[0]).Cast<IVersionCompatibilityItem>().Select(q=>q.Message)));
  Tidy(m,plan);
  // Title, subject, author, keywords, comment, and every custom property: each is stored in several places, so SolidWorks empties them itself.
  for(int i=0;i<5;i++)m.SummaryInfo[i]="";
  foreach(string c in new[]{""}.Concat((string[])m.GetConfigurationNames())){var p=m.Extension.get_CustomPropertyManager(c);foreach(string n in (string[])p.GetNames()??new string[0])Need(p.Delete2(n)==0,"property "+n+" stays");}
  var o=(IAdvancedSaveAsOptions)m.Extension.GetAdvancedSaveAsOptions(0);o.SaveAsPreviousVersion=18000;  // 2025
  // SaveAs3 ignores its file name for an older version and still returns true, so the target goes in here.
  object ids,names,paths;o.GetItemsNameAndPath(out ids,out names,out paths);var nm=(string[])names;var pt=(string[])paths;Need(nm.Length==1,"the part refers to other files");
  nm[0]=Path.GetFileName(target);pt[0]=Path.GetDirectoryName(target);o.ModifyItemsNameAndPath(ids,nm,pt);
  int e=0,w=0;Need(m.Extension.SaveAs3(target,0,1,null,o,ref e,ref w)&&File.Exists(target),"not saved, error "+e);return null;
 }
 static object Compare(IModelDoc2 m,Dictionary<string,object> plan){
  string now=(string)plan["source"],pub=(string)plan["target"];var p=Open(pub);var names=((Dictionary<string,object>)plan["bodies"]).ToDictionary(k=>k.Key,k=>(string)k.Value);
  var was=Raw(m);var pubWas=Raw(p);var described=Describe(p,pub);
  var lost=Tree(m).Except(Tree(p)).ToArray();var r=new List<object>();
  foreach(string size in new[]{"as saved"}.Concat(((System.Collections.IEnumerable)plan["sizes"]).Cast<string>())){
   var d=new Dictionary<string,object>{{"size",size}};r.Add(d);
   try{
    var x=Set(m,size,was).ToDictionary(k=>names.ContainsKey(k.Key)?names[k.Key]:k.Key,k=>Measure(k.Value));var y=Set(p,size,pubWas);
    Need(x.Keys.OrderBy(q=>q).SequenceEqual(y.Keys.OrderBy(q=>q)),"bodies differ: "+String.Join(", ",y.Keys));
    d["difference"]=x.Max(k=>k.Value.Zip(Measure(y[k.Key]),(u,v)=>Math.Abs(u-v)).Max());d["bodies"]=y.ToDictionary(k=>k.Key,k=>Measure(k.Value));
    var b=y.Values.ToArray();var hit=new Dictionary<string,double>();
    for(int i=0;i<b.Length;i++)for(int j=i+1;j<b.Length;j++){double v=Overlap(b[i],b[j]);if(v>1e-3)hit[b[i].Name+"|"+b[j].Name]=Math.Round(v,3);}
    d["overlaps"]=hit;
   }catch(Exception z){d["error"]=z.Message;}
   Log(size+": "+(d.ContainsKey("error")?"FAILED "+d["error"]:"difference "+((double)d["difference"]).ToString("G3")+", "+((Dictionary<string,double>)d["overlaps"]).Count+" overlaps"));
  }
  var res=new Dictionary<string,object>{{"public",described},{"lost",lost},{"sizes",r}};sw.CloseDoc(p.GetTitle());return res;
 }
 // Only the visible body goes into an STL. solidworks.py compares its volume with the body.
 static object Stl(IModelDoc2 m,Dictionary<string,object> plan){
  // These two are settings of the user, which SolidWorks keeps when it closes, so put them back.
  int quality=sw.GetUserPreferenceIntegerValue(78);bool stay=sw.GetUserPreferenceToggle(71);
  try{
   sw.SetUserPreferenceIntegerValue(78,2);sw.SetUserPreferenceToggle(71,true);   // fine, and in the coordinates of the part
   foreach(var kv in (Dictionary<string,object>)plan["stl"]){
    foreach(var b in Bodies(m))b.HideBody(b.Name!=kv.Key);
    int e=0,w=0;Need(m.Extension.SaveAs3((string)kv.Value,0,1,null,null,ref e,ref w),"STL of "+kv.Key+", error "+e);Log("STL "+kv.Key);
   }
  }finally{sw.SetUserPreferenceIntegerValue(78,quality);sw.SetUserPreferenceToggle(71,stay);}
  foreach(var b in Bodies(m))b.HideBody(false);return Describe(m,(string)plan["source"]);
 }
 [STAThread]static int Main(string[] a){
  CultureInfo.DefaultThreadCurrentCulture=CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
  var js=new JavaScriptSerializer{MaxJsonLength=int.MaxValue};var plan=js.Deserialize<Dictionary<string,object>>(File.ReadAllText(a[0]));int bad=0;
  var proc=Process.Start(new ProcessStartInfo((string)plan["exe"]){WindowStyle=ProcessWindowStyle.Hidden});
  try{
   for(int i=0;i<120&&sw==null&&!proc.HasExited;i++){System.Threading.Thread.Sleep(1000);try{sw=Find(proc.Id);}catch(COMException){}}
   Need(sw!=null&&sw.GetDocumentCount()==0,"no own SolidWorks");Log("SolidWorks "+proc.Id);sw.CommandInProgress=true;
   var m=Open((string)plan["source"]);string job=(string)plan["job"];object r=job=="inspect"?Describe(m,(string)plan["source"]):job=="save2025"?Save2025(m,plan):job=="compare"?Compare(m,plan):Stl(m,plan);
   if(r!=null)File.WriteAllText((string)plan["report"],js.Serialize(r));
   sw.CloseDoc(m.GetTitle());
  }catch(Exception x){Log("FAILED "+x.Message);bad=1;}
  finally{ // Windows can open a file of ethan in this process. Close only our copies, and leave the window to him if anything else is open.
   int left=-1;   // not known
   try{
    if(sw!=null){
     sw.CommandInProgress=false;
     foreach(IModelDoc2 d in ((object[])sw.GetDocuments()??new object[0]).Cast<IModelDoc2>().ToArray())if(ours.Contains(d.GetPathName()))sw.CloseDoc(d.GetTitle());
     left=sw.GetDocumentCount();
     if(left>0){sw.Visible=true;sw.UserControl=true;Log("someone else opened a document in this SolidWorks ("+proc.Id+"); it stays open");}else if(left==0)sw.ExitApp();
    }
   }catch(COMException){}
   if(left==0){if(!proc.WaitForExit(20000)&&sw.GetDocumentCount()==0)proc.Kill();}else if(left<0&&!proc.HasExited)Log("cannot tell what is open in SolidWorks "+proc.Id+", so it was not ended: tell ethan");
  }
  return bad;
 }
}
