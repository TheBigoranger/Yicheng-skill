// Example for Sw.cs: an angle bracket with a hole and a rounded slot. OUT.exe NEW_FOLDER [Name=value ...]
// pwsh sw.ps1 bracket.exe bracket.cs; ./bracket.exe out Width=50
using System;using System.Globalization;using System.IO;using System.Linq;
static class Bracket{
 [STAThread]static int Main(string[] a){
  double z;if(a.Length==0||a.Skip(1).Any(q=>q.Split('=').Length!=2||!double.TryParse(q.Split('=')[1],NumberStyles.Float,CultureInfo.InvariantCulture,out z)||!(z>0&&z<1e6))){Console.WriteLine("bracket.exe NEW_FOLDER [Name=millimetres ...]");return 2;}
  return Sw.Run(()=>{
  string dir=Path.GetFullPath(a[0]);Sw.Need(!Directory.Exists(dir),"Exists already: "+dir);
  Sw.Need(a.Skip(1).All(q=>"Width Depth Height Wall Hole Slot".Split(' ').Contains(q.Split('=')[0])),"Unknown size");Directory.CreateDirectory(dir);
  var sizes=new[]{"Width=40","Depth=30","Height=25","Wall=3","Hole=6","Slot=8"}.Select(d=>a.Skip(1).FirstOrDefault(q=>q.Split('=')[0]==d.Split('=')[0])??d).ToArray();
  Sw.NewPart(sizes);D W=Sw.G("Width"),E=Sw.G("Depth"),H=Sw.G("Height"),t=Sw.G("Wall"),h=Sw.G("Hole"),s=Sw.G("Slot");
  Sw.Begin("Right");Sw.Shape(0,0,E,0,E,t,t,t,t,H,0,H);Sw.Boss("Angle",0,W);
  Sw.Begin("Front");Sw.Circle(W*.25,E*.6,h);Sw.Cut("Hole",0,t);
  D x=W*.7,y=E*.5,r=s*.5,L=E*.8;
  Sw.Begin("Front");Sw.Shape(x-r,y,x+r,y,x+r,L,"arc",x,L,x-r,L);Sw.Cut("Slot",0,t);
  double want=W.V*(E.V*t.V+(H.V-t.V)*t.V)-Math.PI*h.V*h.V/4*t.V-(s.V*(L.V-y.V)+Math.PI*s.V*s.V/8)*t.V;
  Sw.Need(Math.Abs(Sw.Volume()-want)<1e-3,"Volume "+Sw.Volume()+", expected "+want);
  Sw.Save(Path.Combine(dir,"Bracket.SLDPRT"),"Material=PETG","Revision=R1");
  Sw.Copy(Path.Combine(dir,"Bracket.STEP"));Sw.Picture(Path.Combine(dir,"bracket.png"));
 });}
}
