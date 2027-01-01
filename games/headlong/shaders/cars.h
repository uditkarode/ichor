// The sculpted car bodies carry the original longitudinal contour and cabin height in UV.
float h11(float a){float t=frac(a*.1031);t*=t+33.33;t*=t+t;return frac(t);}
float h21(float2 q){float3 t=frac(q.xyx*.1031);t+=dot(t,t.yzx+33.33);return frac((t.x+t.y)*t.z);}
float bodyTone(FRAME, uint kind, float4 data, float3 p, float3 normal, float2 vQ){
 float4 uB1,uW1,uC1;
 if(kind==0u){uB1=float4(0.93,2.35,1.45,0); uW1=float4(-1.42,1.42,0.335,0);uC1=float4(-1.02, -.18, .95, 1.72);}
 else if(kind==1u){uB1=float4(0.97,2.2,1.22,0); uW1=float4(-1.32,1.34,0.35,0);uC1=float4(-.78, .05, .55, 1.75);}
 else if(kind==2u){uB1=float4(0.99,2.4,1.78,0); uW1=float4(-1.45,1.45,0.39,0);uC1=float4(-1.15, -.45, 1.75, 2.2);}
 else if(kind==3u){uB1=float4(1.03,2.75,2.45,1); uW1=float4(-1.75,1.6,0.36,0);uC1=float4(-2.15, -1.35, 2.68, 2.74);}
 else if(kind==4u){uB1=float4(1.27,5.8,3.1,2); uW1=float4(-3.7,3.1,0.48,0);uC1=float4(-5.79, -5.7, 5.7, 5.79);}
 else{uB1=float4(0.93,2.35,1.45,0); uW1=float4(-1.42,1.42,0.335,1);uC1=float4(-1.02, -.18, .95, 1.72);}

 float flags=round(data.w/16),a=data.w-flags*16;
 float3 d=p-data.xyz;
 float3 vL=float3(d.x*cos(a)-d.z*sin(a),d.y,d.z*cos(a)+d.x*sin(a));
 float uTime=F.param_clock, uLamp=.3+smoothstep(0.,1.,F.param_light)*smoothstep(3.,2.,F.param_light);
 float4 vSt=float4(.55+.45*saturate(uLamp),abs(fmod(flags,2.)),floor(flags/2.),h11(float(kind)+.36));
 float3 vPt=float3(.19+.37*vSt.w),vBP=p,cameraPosition=F.camera_position;
 float cGl,cRg,cMt,cBase,cCr,cDr;
    float r=vQ.x, z=vL.z, y=vL.y, ax=abs(vL.x), hw=uB1.x, hl=uB1.y, H=uB1.z, bx=uB1.w; float3 col=float3(.10+.62*sqrt(dot(vPt,float3(.3,.55,.15)))); cBase=col.r; cCr=0.; cDr=0.; float3 em=float3(0.); cGl=0.; cRg=.38; cMt=.35;
    float fw=length(float2(length(p-cameraPosition)*.001,length(p-cameraPosition)*.001))+.001; float seamK=1.-smoothstep(.01,.05,fw);
    if(r<5.5){
      float R=uW1.z; float dw=min(length(float2(z-uW1.x,y-R)),length(float2(z-uW1.y,y-R)));
      if(r<1.9&&dw<R+.065&&ax>hw*.6) return .08;
      if(r<1.9&&dw<R+.10){ col=bx>.5?float3(.02):col*.5; if(bx>.5)cRg=.8; }
      bool front=z<-hl+.24, rear=z>hl-.20;
      if(r<1.){ // flanks
        float sm=0.; if(bx<1.5){ sm=max(sm,smoothstep(.012+fw,.004,abs(z-uC1.x-.12))); sm=max(sm,smoothstep(.012+fw,.004,abs(z-(uC1.x+uC1.w)*.5+.03))); if(bx<.5)sm=max(sm,smoothstep(.012+fw,.004,abs(z-uC1.w+.35))*step(R*2.,y)); }
        else { sm=max(smoothstep(.02+fw,.005,abs(frac(z/1.9)-.5)*1.9),smoothstep(.02,.0,abs(y-.62))); }
        col*=1.-.85*sm*seamK*step(.34,y);
        if(bx<.5){ for(int i=0;i<2;i++){ float hz=i==0?(uC1.x+uC1.w)*.5-.24:uC1.w-.58; if(abs(z-hz)<.095&&abs(y-(uC1.y*.0+.80*H/1.45-.02))<.014){col=float3(.5);cMt=.9;cRg=.25;} } }
        float cy=mix(.60,.70,smoothstep(-hl,hl,z))*(bx>.5?1.35:H/1.45); if(bx<1.5){ cCr+=.9*smoothstep(.016+fw,.0,abs(y-cy)); cCr-=.45*smoothstep(.0,.02,cy-y)*smoothstep(.16,.02,cy-y); }
        if(uW1.w>.5&&abs(z)<1.75){ float2 k=floor(float2(z*9.,(y-.655)*9.)); if(k.y>=0.&&k.y<2.){ float q=fmod(k.x+k.y,2.); col=float3(q*.7); cRg=.5; } }
        if(bx>.5&&bx<1.5&&z>-.5){ float ly=y-.78; if(abs(ly)<.10){ col=float3(.62); cRg=.5; if(abs(ly)>.065&&abs(ly)<.08)col=float3(.1); } }
        if(bx>1.5&&abs(y-.80)<.035){ col=float3(.62); cRg=.5; }
        if(bx<.5&&z<-.9&&z>-1.15&&abs(y-.60)<.03&&H<1.3){ col=float3(.01);cRg=.5; } // sport vent
        if(y<.32){ col=float3(.018); cRg=.75; cMt=0.; }
      }
      if(vQ.y>.16){ // greenhouse
        float pB=(uC1.x+uC1.w)*.5; bool gs=false;
        if(bx<.5){ gs=r>1.05&&r<1.90&&z>uC1.x+.10&&z<uC1.w-.16&&abs(z-pB+.03)>.045; if(z>uC1.z+.02) gs=gs&&abs(z-uC1.z-.10)>.03; }
        else if(bx<1.5){ gs=r>1.05&&r<1.72&&z>uC1.x+.22&&z<-.55; }
        else { float f=abs(frac(z/1.42)-.5); gs=r>1.03&&r<1.80&&f<.468&&abs(z)<hl-.32; if(abs(z+4.72)<.62||abs(z-.35)<.66){ gs=y>.5&&y<2.72&&min(abs(z+4.72),abs(z-.35))>.03&&abs(abs(z<-3.?z+4.72:z-.35)-.60)>.05; } }
        bool ws=r>2.05&&r<3.5&&z>uC1.x+.05&&z<uC1.y-.02&&bx<1.5; bool rw=r>2.07&&r<3.5&&z>uC1.z+.05&&z<uC1.w-.07&&bx<.5;
        if(bx<.5&&r>2.25&&r<=3.&&z<uC1.x-.02&&z>-hl+.2&&abs(ax-hw*(.50+.10*(z+hl)))<.008+min(length(p-cameraPosition)*.001,.012)) col*=.2; // bonnet shut lines
        if(bx<.5&&uW1.w<.5&&vSt.w>.35&&r>2.35&&z>uC1.y+.12&&z<uC1.y+.72) gs=true; // sunroof
        if(bx>.5&&bx<1.5&&r<2.&&z>-.4&&z<2.3&&y>1.25){ float2 q=float2(z-.95,y-1.78); float ring=abs(length(q)-.36); if(ring<.05||max(abs(q.x)-.05,abs(q.y)-.22)<0.||max(abs(q.x)-.22,abs(q.y)-.04)<0.){ col=float3(.66); cRg=.5; } } // courier roundel
        if(bx>1.5&&r>1.86&&r<2.05){ col=float3(.66); cRg=.5; }
        if(gs||ws||rw)cGl=1.;
        if(ws||(gs&&bx<1.5)){ float dx=ws?vL.x:(z-uC1.y-.22)*1.; float hx=ws?-.36:0.; float hyy=uB1.z*.80; if(bx>.5)hyy=1.72; float hd=length(float2(dx-hx,(y-hyy)*.95))-.115; float sh=max(abs(dx-hx)-.24,abs(y-hyy+.24)-.11); if(min(hd,sh)<0.&&vSt.x>.01)cDr=1.; if(ws&&length(float2(dx-.36,y-hyy+.03))<.105)cDr=max(cDr,step(.55,vSt.w)*step(.01,vSt.x)); } else if(r>1.&&r<2.07&&bx<1.5&&z>uC1.x&&z<(bx<.5?uC1.w:-.5)){ col=bx<.5?float3(.012):col; }
      }
      if(r>3.5){ // fascias
        if(bx>.5&&r<4.5&&bx>1.5&&y>1.25&&y<2.62&&ax<1.06)cGl=1.;
        if(bx>1.5&&r>4.5&&y>1.7&&y<2.5&&ax<.9)cGl=1.;
        if(bx>.5&&bx<1.5&&r>4.5&&y>1.35&&y<2.0&&ax<.86&&ax>.05)cGl=1.;
        if(bx>.5&&bx<1.5&&r>4.5&&ax<.015)col*=.2;
        if(bx>1.5&&r<4.5&&y>2.68&&y<2.96&&ax<.9){ col=float3(.01); float2 g=float2(vL.x*-1.,y-2.68)*float2(34.,34.); float2 c=floor(g); float on=step(.42,h21(c*.7+floor(vSt.w*9.)))*step(1.,c.y)*step(c.y,7.)*step(abs(frac(c.x/6.)-.5),.34); em=float3(1.,.55,.08)*on*step(length(frac(g)-.5),.42)*3.; }
      }
      float hy=bx>1.5?.86:H*.465; float sc=H/1.45; if(bx>.5&&bx<1.5)hy=.95; if(bx<.5&&H<1.3)hy=.56; if(bx<.5&&H>1.6)hy=.90;
      if(front&&r<4.5&&cGl<.5){
        float hx=hw*.74; float2 q=float2(ax-hx,y-hy-(ax-hx)*.12); float hh=bx>1.5?.10:.062; float d=max(abs(q.x)-hw*.24,abs(q.y)-hh);
        float gr=max(ax-hw*.42,abs(y-hy+.02-(bx>1.5?.1:0.))-(H>1.6&&bx<.5?.13:.075));
        float low=max(ax-hw*.70,abs(y-.36)-.065);
        if(gr<0.||low<0.){ col=float3(.012)+float3(.10)*step(.6,frac(y*26.))*step(gr,0.); cRg=.35; if(abs(gr)<.012&&gr<0.){col=float3(.55);cMt=1.;cRg=.2;} }
        if(d<0.){ col=float3(.02);cRg=.1; float pj=min(length(q-float2(-.075,0.)),length(q-float2(.085,0.))); float beam=smoothstep(.055,.03,pj); float drl=smoothstep(.014,.006,abs(d+.014));
          em=float3(.88,.94,1.)*(beam*9.+drl*3.2+.06)*(.35+.65*vSt.x); float bk=step(.5,frac(uTime*1.4)); em+=float3(1.,.38,.02)*6.*step(d,-.0)*step(ax*sign(vL.x)*vSt.z,-.01)*bk*step(.5,abs(vSt.z)); }
        if(ax<.26&&abs(y-.36)<.055&&bx<1.5){ col=float3(.5,.48,.4);cRg=.5;cMt=0.;}
      }
      if(rear&&(r<1.01||r>3.5)&&cGl<.5){
        float ty=bx>1.5?1.1:bx>.5?1.05:H<1.3?.74:H>1.6?.98:.86; float tx=hw*.72; float2 q=float2(ax-tx,y-ty); bool bar=bx<.5&&vSt.w>.45;
        float d=bx>.5?max(abs(ax-hw*.88)-.07,abs(y-ty)-.24):max(abs(q.x)-hw*.27,abs(q.y)-.062+.02*q.x); if(bar)d=min(d,max(ax-hw*.6,abs(y-ty-.015)-.016));
        if(d<0.){ col=float3(.12,.004,.004);cRg=.12; float rim=smoothstep(.022,.008,abs(d+.016)); em=float3(1.,.022,.012)*(1.6+rim*5.+vSt.y*9.)*(.25+.75*vSt.x);
          float bk=step(.5,frac(uTime*1.4)); em=mix(em,float3(1.,.30,.01)*7.,step(.5,abs(vSt.z))*bk*step(.01,vL.x*vSt.z)*step(abs(q.y),.03)); }
        if(ax<.27&&abs(y-(bx>.5?.62:ty-.22))<.06){ col=float3(.62,.58,.42)*(.55+.45*step(.35,h21(floor(float2(vL.x*22.,1.+vSt.w*50.)))*step(abs(y-(bx>.5?.62:ty-.22)),.035)));cRg=.5;cMt=0.; em+=col*.35*vSt.x; }
        if(y<.42&&bx<1.5){ col=float3(.02);cRg=.7; if(abs(ax-.55)<.09&&abs(y-.33)<.03){col=float3(.4);cMt=1.;cRg=.2;} }
      }
      if(cGl>.5){ col=float3(.012,.014,.016); cRg=.03; cMt=0.;
        if(bx>1.5){ float3 rd=normalize(vBP-cameraPosition); float gz=z+rd.z/max(abs(rd.x),.2)*.9; float seat=step(y,1.75+.12*step(.5,frac(gz*1.1))); float per=step(length(float2((frac(gz*.9)-.5)*1.1,y-1.98)),.15)*step(.45,h11(floor(gz*.9)+vSt.w*31.));
          em=mix(float3(1.,.86,.62)*(.85+.3*y*.3),float3(.16,.12,.10),max(seat*.8,per))*(.20+.55*clamp(uLamp,0.,1.3)); if(y>2.45)em*=1.5; }
        else { em+=float3(.02,.05,.07)*vSt.x*step(r,3.)*smoothstep(1.3,1.05,y)*uLamp*.5; } }
    } else if(r<6.5){ col=float3(.006); cRg=1.; cMt=0.; }
    else if(r>8.5){ col=float3(.45); cRg=.5; }
    else if(r>7.5){ col=float3(.9,.6,.1); cRg=.5; em=float3(1.,.72,.25)*1.6*vSt.x; if(abs(y-1.54)<.045&&step(.5,frac(vL.x*9.))*step(ax,.24)>.5)em*=.05; }
 float3 nw=normal,V=normalize(p-cameraPosition),rr=reflect(V,nw);
 float lit=saturate(dot(nw,float3(.2,.38,.45)));
 float Fr=pow(1.-saturate(dot(nw,-V)),3.),tone;
      if(vQ.x>5.5&&vQ.x<6.5) tone=.1;
      else if(cGl>.5){ float dg=frac(vL.z*.42+vL.y*.62+vL.x*.30); float dn=length(vBP-cameraPosition); tone=.22+(step(.58,dg)*step(dg,.72)+step(.77,dg)*step(dg,.81))*(1.7+.9*lit)*step(uB1.w,1.5); if(cDr>.5)tone=max(tone,1.25); }
      else if(abs(cRg-.38)<.001){ float m=clamp(col.r/cBase,0.,1.); tone=1.42+.85*(cBase-.35)+.95*smoothstep(.25,.85,nw.y)+.75*lit+.45*smoothstep(.28,.34,rr.y+.05*sin(vL.z*2.1))*step(nw.y,.8)+.5*Fr-.85*smoothstep(.72,.26,vL.y)+cCr; tone=clamp(tone,.75,3.25)*m; }
      else tone=min(col.r*5.5,3.7);
      float eL=dot(em,float3(.3,.52,.18)); tone=max(tone,4.25*(1.-exp(-2.15*eL)));
 return tone;
}
