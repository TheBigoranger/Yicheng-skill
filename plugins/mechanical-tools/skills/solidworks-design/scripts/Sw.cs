// Building blocks for a parametric part in a running SolidWorks. Compile with sw.ps1. bracket.cs is a complete example.
// Every size is an equation, every sketch is fully defined from the origin, every feature is checked as it is built.
// Coordinates are those of SolidWorks: the Front plane is x,y, so print with z up. Lengths in mm. C# 5 only, that is what the Windows compiler knows.
using System;using System.IO;using System.Linq;using System.Collections.Generic;using System.Globalization;
using System.Runtime.InteropServices;using System.Runtime.InteropServices.ComTypes;
using SolidWorks.Interop.sldworks;

// A length k + c, where k is the value of the equation text s and c a constant. Write positions as G("Width")-G("Wall")+2.
public class D{
 public readonly double k,c;public readonly string s;
 public D(double k,string s,double c=0){this.k=k;this.s=s;this.c=c;}
 public double V{get{return k+c;}}
 public static implicit operator D(double v){return new D(0,null,v);}
 public static D operator-(D a){return new D(-a.k,a.s==null?null:"-("+a.s+")",-a.c);}
 public static D operator+(D a,D b){return new D(a.k+b.k,a.s==null?b.s:b.s==null?a.s:a.s+"+"+b.s,a.c+b.c);}
 public static D operator-(D a,D b){return a+(-b);}
 public static D operator*(D a,double f){return new D(a.k*f,a.s==null?null:"("+a.s+")*"+f.ToString("R",CultureInfo.InvariantCulture),a.c*f);}
 public bool Same(D o){return s==o.s&&Math.Abs(V-o.V)<1e-9;}
 public string Text(){   // a dimension is positive, so a negative position gets a leading minus
  if(s==null)return null;double r=Math.Round(c,6);string t=s+(r==0?"":(r<0?"-":"+")+Math.Abs(r).ToString("0.######",CultureInfo.InvariantCulture));return V<0?"-("+t+")":t;
 }
}

public static class Sw{
 const double mm=.001;const int AskForDimension=10,PartTemplate=8;
 public static ISldWorks app;public static IModelDoc2 m;
 static ISketchManager sm;static IFeatureManager fm;static IEquationMgr eq;static ISketch sk;static string plane;static double[] tr;static double norm;
 static readonly Dictionary<string,D> g=new Dictionary<string,D>();

 [DllImport("ole32.dll")]static extern int GetRunningObjectTable(int r,out IRunningObjectTable rot);
 [DllImport("ole32.dll")]static extern int CreateBindCtx(int r,out IBindCtx ctx);
 public static void Need(bool ok,string s){if(!ok)throw new Exception(s);}
 public static void Log(string f,params object[] a){Console.WriteLine(f,a);Console.Out.Flush();}

 static void Connect(){
  string pid=System.Environment.GetEnvironmentVariable("SW_PID");
  if(String.IsNullOrEmpty(pid)){
   Need(System.Diagnostics.Process.GetProcessesByName("SLDWORKS").Length==1,"Start one SolidWorks, or set SW_PID");app=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");return;
  }
  IRunningObjectTable rot;GetRunningObjectTable(0,out rot);IEnumMoniker all;rot.EnumRunning(out all);IBindCtx ctx;CreateBindCtx(0,out ctx);var a=new IMoniker[1];
  while(app==null&&all.Next(1,a,IntPtr.Zero)==0){
   string n;try{a[0].GetDisplayName(ctx,null,out n);}catch(Exception){continue;}
   if(n.IndexOf("solidworks_pid_",StringComparison.OrdinalIgnoreCase)<0||!n.EndsWith("_"+pid))continue;
   object o;rot.GetObject(a[0],out o);app=(ISldWorks)o;
  }
  Need(app!=null&&app.GetProcessID().ToString()==pid,"No SolidWorks with process id "+pid);
 }

 // Runs work and returns the exit code. A new part that fails stays open and unsaved, so the failing sketch or feature can be looked at.
 public static int Run(Action work){
  CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;bool ask=false,busy=false;
  try{Connect();busy=app.CommandInProgress;ask=app.GetUserPreferenceToggle(AskForDimension);app.CommandInProgress=true;app.SetUserPreferenceToggle(AskForDimension,false);work();return 0;}
  catch(Exception x){Log("FAILED {0}{1}",x,m!=null&&m.GetPathName()==""?"\nLeft open: "+m.GetTitle():"");return 1;}
  finally{if(app!=null){Fast(false);try{if(sm!=null){sm.AddToDB=false;sm.AutoSolve=true;sm.DisplayWhenAdded=true;}}catch(COMException){}app.SetUserPreferenceToggle(AskForDimension,ask);app.CommandInProgress=busy;}}
 }
 static void Fast(bool on){if(m==null||eq==null||fm==null)return;try{eq.AutomaticRebuild=!on;fm.EnableFeatureTree=!on;var v=(IModelView)m.ActiveView;if(v!=null)v.EnableGraphicsUpdate=!on;}catch(COMException){}}

 // sizes: "Width=40","Half=\"Width\"/2". A later one may use the earlier ones.
 public static void NewPart(params string[] sizes){
  string template=app.GetUserPreferenceStringValue(PartTemplate);
  if(!File.Exists(template)){   // the preference can be empty: take the template that came with this version
   string year=(int.Parse(app.RevisionNumber().Split('.')[0])+1992).ToString(),root=Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.CommonApplicationData),"SOLIDWORKS","SOLIDWORKS "+year,"templates");
   template=Path.Combine(root,"Part.PRTDOT");
  }
  m=(IModelDoc2)app.NewDocument(template,0,0,0);Need(m!=null,"New part from the default template: \""+template+"\"");
  m.SetUnits(0,1,0,3,false);sm=m.SketchManager;fm=m.FeatureManager;eq=(IEquationMgr)m.GetEquationMgr();g.Clear();Fast(true);
  foreach(var q in sizes){int i=q.IndexOf('=');Equation(q.Substring(0,i).Trim(),q.Substring(i+1).Trim());}
  ReadSizes();
 }
 static void ReadSizes(){
  g.Clear();eq.EvaluateAll();for(int i=0;i<eq.GetCount();i++)if(eq.GlobalVariable[i]){var n=eq.Equation[i].Split('"')[1];g[n]=new D(eq.Value[i],"\""+n+"\"");}
 }
 static void Equation(string name,string value){Need(eq.Add2(-1,"\""+name+"\" = "+value,false)>=0,"Equation "+name+" = "+value);}
 public static D G(string n){Need(g.ContainsKey(n),"No size "+n);return g[n];}

 static void Mine(){Need(Object.ReferenceEquals(app.ActiveDoc,m),"The active document changed");}
 // Starts a sketch on "Front" (x,y), "Top" (x,z) or "Right" (y,z). Draw with Shape, Rect and Circle, then finish with Boss or Cut.
 public static void Begin(string on){
  Mine();plane=on;m.ClearSelection2(true);
  Need(m.Extension.SelectByID2(on+" Plane","PLANE",0,0,0,false,0,null,0),"No plane "+on+" Plane (is this an English template?)");
  sm.InsertSketch(true);sk=(ISketch)m.GetActiveSketch2();tr=(double[])sk.ModelToSketchTransform.ArrayData;
  norm=on=="Front"?tr[8]:on=="Right"?tr[2]:tr[5];sm.AddToDB=true;sm.DisplayWhenAdded=false;
 }

 static D[] Map(D a,D b){
  int i=plane=="Right"?1:0,j=plane=="Front"?1:2;var r=new D[2];
  for(int k=0;k<2;k++)r[k]=Math.Abs(tr[3*i+k])>.5?(tr[3*i+k]>0?a:-a):(tr[3*j+k]>0?b:-b);return r;
 }
 // Ties a point to the origin. null: that coordinate already follows from a horizontal or vertical line.
 static void Place(ISketchPoint p,D x,D y){
  var v=new[]{x,y};foreach(var q in v)Need(q==null||q.s==null||Math.Abs(q.V)>=1e-9,"The position "+(q==null?"":q.s)+" is 0 now and would lose its equation. Build with other sizes first, then change them");
  if(x!=null&&y!=null&&Math.Abs(x.V)+Math.Abs(y.V)<1e-9){Origin();p.Select4(true,null);m.SketchAddConstraints("sgCOINCIDENT");return;}
  for(int k=0;k<2;k++)if(v[k]!=null){
   if(Math.Abs(v[k].V)>=1e-9)Dim(p,k,v[k]);
   else{Origin();p.Select4(true,null);m.SketchAddConstraints(k==0?"sgVERTICALPOINTS2D":"sgHORIZONTALPOINTS2D");}   // a dimension of 0 is not possible
  }
 }
 static void Origin(){Need(m.Extension.SelectByID2("Point1@Origin","EXTSKETCHPOINT",0,0,0,false,0,null,0),"Origin");}
 static void Dim(ISketchPoint p,int axis,D want){
  double a=p.X,b=p.Y;m.ClearSelection2(true);
  Need(Math.Abs(want.V)>1e-6,"Zero dimension");
  Origin();Need(p.Select4(true,null),"Point");
  double u=axis==0?a/2:a+Math.Sign(a)*.006,v=axis==1?b/2:b+Math.Sign(b)*.006,x=u*tr[0]+v*tr[1],y=u*tr[3]+v*tr[4],z=u*tr[6]+v*tr[7];
  var dd=(IDisplayDimension)(axis==0?m.AddHorizontalDimension2(x,y,z):m.AddVerticalDimension2(x,y,z));Need(dd!=null,"Dimension at "+a+" "+b+" axis "+axis);
  if(want.s!=null)Equation(((IDimension)dd.GetDimension2(0)).FullName.Split('@')[0]+"@"+((IFeature)sk).Name,want.Text());
 }
 // Points are D,D pairs. An arc is written as "arc",cx,cy between its end points and turns the short way. Half a turn goes outwards.
 public static void Shape(params object[] q){
  var pts=new List<D[]>();var arc=new Dictionary<int,D[]>();Func<object,D> d=o=>o as D??(D)Convert.ToDouble(o);
  for(int i=0;i<q.Length;)if(q[i] is string){arc[pts.Count-1]=Map(d(q[i+1]),d(q[i+2]));i+=3;}else{pts.Add(Map(d(q[i]),d(q[i+1])));i+=2;}
  int n=pts.Count;var from=new ISketchPoint[n];var to=new ISketchPoint[n];var seg=new ISketchSegment[n];sm.AddToDB=true;
  for(int i=0;i<n;i++){
   var a=pts[i];var b=pts[(i+1)%n];
   if(arc.ContainsKey(i)){
    var c=arc[i];double turn=(a[0].V-c[0].V)*(b[1].V-c[1].V)-(a[1].V-c[1].V)*(b[0].V-c[0].V);
    if(Math.Abs(turn)<1e-9){double u=pts.Average(o=>o[0].V)-a[0].V,v=pts.Average(o=>o[1].V)-a[1].V;turn=(b[0].V-a[0].V)*v-(b[1].V-a[1].V)*u;}   // half a turn bulges away from the other points
    var s=(ISketchArc)sm.CreateArc(c[0].V*mm,c[1].V*mm,0,a[0].V*mm,a[1].V*mm,0,b[0].V*mm,b[1].V*mm,0,(short)(turn>0?1:-1));Need(s!=null,"Arc");
    seg[i]=(ISketchSegment)s;from[i]=(ISketchPoint)s.GetStartPoint2();to[i]=(ISketchPoint)s.GetEndPoint2();
    if(Math.Abs(from[i].X-a[0].V*mm)+Math.Abs(from[i].Y-a[1].V*mm)>1e-8){var t=from[i];from[i]=to[i];to[i]=t;}
   }else{
    var s=(ISketchLine)sm.CreateLine(a[0].V*mm,a[1].V*mm,0,b[0].V*mm,b[1].V*mm,0);Need(s!=null,"Line");
    seg[i]=(ISketchSegment)s;from[i]=(ISketchPoint)s.GetStartPoint2();to[i]=(ISketchPoint)s.GetEndPoint2();
   }
  }
  sm.AddToDB=false;sm.AutoSolve=false;
  for(int i=0;i<n;i++){
   int j=(i+1)%n;
   if(!Object.ReferenceEquals(to[i],from[j])){m.ClearSelection2(true);to[i].Select4(false,null);from[j].Select4(true,null);m.SketchAddConstraints("sgMERGEPOINTS");}
   for(int k=0;k<2;k++)if(!arc.ContainsKey(i)&&pts[i][k].Same(pts[j][k])){m.ClearSelection2(true);seg[i].Select4(false,null);m.SketchAddConstraints(k==0?"sgVERTICAL":"sgHORIZONTAL");}
  }
  for(int i=0;i<n;i++){  // merging replaces points, so ask the segments again
   int j=(i+n-1)%n;ISketchPoint p;
   if(arc.ContainsKey(i)){
    var s=(ISketchArc)seg[i];var x=(ISketchPoint)s.GetStartPoint2();var y=(ISketchPoint)s.GetEndPoint2();
    p=Math.Abs(x.X-pts[i][0].V*mm)+Math.Abs(x.Y-pts[i][1].V*mm)<1e-7?x:y;
   }else p=(ISketchPoint)((ISketchLine)seg[i]).GetStartPoint2();
   Place(p,arc.ContainsKey(j)||!pts[i][0].Same(pts[j][0])?pts[i][0]:null,arc.ContainsKey(j)||!pts[i][1].Same(pts[j][1])?pts[i][1]:null);
  }
  foreach(var i in arc.Keys){
   var a=pts[i];var b=pts[(i+1)%n];int k=Math.Abs(b[1].V-a[1].V)>Math.Abs(b[0].V-a[0].V)?0:1;
   Place((ISketchPoint)((ISketchArc)seg[i]).GetCenterPoint2(),k==0?arc[i][0]:null,k==1?arc[i][1]:null);
  }
  m.ClearSelection2(true);sm.AutoSolve=true;sm.AddToDB=true;
 }
 public static void Rect(D x,D y,D x2,D y2){Shape(x,y,x2,y,x2,y2,x,y2);}
 public static void Circle(D x,D y,D diameter){
  var c=Map(x,y);sm.AddToDB=true;var s=(ISketchArc)sm.CreateCircleByRadius(c[0].V*mm,c[1].V*mm,0,diameter.V*mm/2);Need(s!=null,"Circle");
  sm.AddToDB=false;sm.AutoSolve=false;Place((ISketchPoint)s.GetCenterPoint2(),c[0],c[1]);
  m.ClearSelection2(true);((ISketchSegment)s).Select4(false,null);double u=(c[0].V+diameter.V)*mm,v=(c[1].V+diameter.V)*mm;
  var dd=(IDisplayDimension)m.AddDiameterDimension2(u*tr[0]+v*tr[1],u*tr[3]+v*tr[4],u*tr[6]+v*tr[7]);Need(dd!=null,"Diameter");
  if(diameter.s!=null)Equation(((IDimension)dd.GetDimension2(0)).FullName.Split('@')[0]+"@"+((IFeature)sk).Name,diameter.Text());
  m.ClearSelection2(true);sm.AutoSolve=true;sm.AddToDB=true;
 }
 public static double Volume(){return ((object[])((IPartDoc)m).GetBodies2(0,false)??new object[0]).Cast<IBody2>().Sum(b=>((double[])b.GetMassProperties(1))[3])*1e9;}
 static void Link(IFeature f,params D[] want){  // tie the feature's own dimensions to their equation texts, equal sizes share one text
  foreach(var a in want)foreach(var b in want)Need(Math.Abs(Math.Abs(a.V)-Math.Abs(b.V))>1e-6||a.Text()==b.Text(),f.Name+": start and depth are both "+Math.Abs(a.V)+" mm but come from different sizes. Build with unequal sizes first, then change them");
  foreach(var w in want.Where(x=>x.s!=null).GroupBy(x=>Math.Round(Math.Abs(x.V),6)).Select(q=>q.First())){
   int hits=0;for(var dd=(IDisplayDimension)f.GetFirstDisplayDimension();dd!=null;dd=(IDisplayDimension)f.GetNextDisplayDimension((DisplayDimension)dd)){
    var d=(IDimension)dd.GetDimension2(0);if(d.FullName.Contains("@"+f.Name+"@")&&Math.Abs(d.SystemValue*1000-Math.Abs(w.V))<1e-6){Equation(d.Name+"@"+f.Name,w.Text());hits++;}
   }
   Need(hits==want.Count(x=>Math.Abs(Math.Abs(x.V)-Math.Abs(w.V))<1e-9),"Linked "+hits+" dimensions to "+w.s+" in "+f.Name);
  }
 }
 // Adds or removes the sketched shape from the position lo along the plane normal, over depth.
 public static void Boss(string name,D lo,D depth){Finish(name,false,lo,depth);}
 public static void Cut(string name,D lo,D depth){Finish(name,true,lo,depth);}
 static void Finish(string name,bool cut,D lo,D depth){
  Mine();sm.DisplayWhenAdded=true;sm.AddToDB=false;m.ClearSelection2(true);var sf=(IFeature)sk;sm.InsertSketch(true);
  Need(sk.GetConstrainedStatus()==3,"Sketch of "+name+" has status "+sk.GetConstrainedStatus());
  double before=Volume();Need(sf.Select2(false,0),"Select sketch");
  bool reverse=((cut?1:-1)*norm>0),flip=lo.V*norm<0;int start=Math.Abs(lo.V)<1e-7?0:3;double off=Math.Abs(lo.V)*mm;
  var f=cut?(IFeature)fm.FeatureCut4(true,false,reverse,0,0,depth.V*mm,0,false,false,false,false,0,0,false,false,false,false,false,true,true,true,true,false,start,off,flip,false)
   :(IFeature)fm.FeatureExtrusion3(true,false,reverse,0,0,depth.V*mm,0,false,false,false,false,0,0,false,false,false,false,true,true,true,start,off,flip);
  Need(f!=null,"Feature "+name);f.Name=name;sf.Name="Sk "+name;m.ClearSelection2(true);
  Link(f,lo,depth);Check(f,before,cut);
 }
 static void Check(IFeature f,double before,bool cut){
  eq.EvaluateAll();m.EditRebuild3();bool warn;int err=f.GetErrorCode2(out warn);double now=Volume();
  Log("{0}: {1:F3} mm3",f.Name,now-before);Need(err==0&&(cut?before-now:now-before)>1e-5,"Result of "+f.Name+" error "+err);
 }
 // Rebuilds everything, stops on any faulty feature or loose sketch, and saves. The target must not exist.
 public static void Save(string file,params string[] properties){
  Mine();Fast(false);eq.EvaluateAll();m.ForceRebuild3(false);
  foreach(var f in Features()){
   bool w;int e=f.GetErrorCode2(out w);Need(e==0,f.Name+" has error "+e);var s=f.GetSpecificFeature2() as ISketch;
   Need(s==null||f.GetTypeName2()!="ProfileFeature"||s.GetConstrainedStatus()==3,f.Name+" is not fully defined");
  }
  foreach(var q in properties){int i=q.IndexOf('=');m.Extension.CustomPropertyManager[""].Add3(q.Substring(0,i),30,q.Substring(i+1),1);}
  m.ShowNamedView2("",7);m.ViewZoomtofit2();SaveAs(file);Log("Saved {0}: {1:F3} mm3, {2} equations",Path.GetFileName(file),Volume(),eq.GetCount());
 }
 static IEnumerable<IFeature> Features(){
  for(var f=(IFeature)m.FirstFeature();f!=null;f=(IFeature)f.GetNextFeature()){yield return f;for(var u=(IFeature)f.GetFirstSubFeature();u!=null;u=(IFeature)u.GetNextSubFeature())yield return u;}
 }
 static void SaveAs(string file,int option=1){int e=0,w=0;file=Path.GetFullPath(file);Need(!File.Exists(file),"Exists already: "+file);Need(m.Extension.SaveAs(file,0,option,null,ref e,ref w)&&e==0,"Save "+file+", error "+e);}
 // Writes a STEP or STL copy, for wall.py, sweep.py and stress.py. It is not the export for printing.
 public static void Copy(string file){Mine();m.ClearSelection2(true);SaveAs(file,3);}
 // Opens a part.
 public static void Open(string file){
  int e=0,w=0;file=Path.GetFullPath(file);m=(IModelDoc2)app.OpenDoc6(file,1,1,"",ref e,ref w);Need(m!=null&&e==0,"Open "+file+", error "+e);
  sm=m.SketchManager;fm=m.FeatureManager;eq=(IEquationMgr)m.GetEquationMgr();app.ActivateDoc3(m.GetTitle(),false,1,ref e);Mine();ReadSizes();
 }
 // A PNG with z up, seen from the direction (x,y,z).
 public static void Picture(string file,double x=.55,double y=-.62,double z=.56,int size=1600){
  Mine();
  double L=Math.Sqrt(x*x+y*y+z*z);x/=L;y/=L;z/=L;double k=Math.Sqrt(x*x+y*y);Need(k>1e-6,"Look a little from the side");
  double a=-y/k,b=x/k,u=-z*b,v=z*a,w=k;var view=(IModelView)m.ActiveView;   // (a,b,0) points right, (u,v,w) up
  view.Orientation3=(MathTransform)((IMathUtility)app.GetMathUtility()).CreateTransform(new[]{a,u,x,b,v,y,0,w,z,0,0,0,1,0,0,0});
  m.ClearSelection2(true);m.ViewZoomtofit2();m.GraphicsRedraw2();
  Need(!File.Exists(file),"Exists already: "+file);string bmp=Path.GetTempFileName();try{Need(m.SaveBMP(bmp,size,size),"Picture "+file);using(var i=System.Drawing.Image.FromFile(bmp))i.Save(Path.GetFullPath(file),System.Drawing.Imaging.ImageFormat.Png);}finally{File.Delete(bmp);}
 }
}
