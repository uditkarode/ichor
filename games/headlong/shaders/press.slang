// City, traffic and rider printing inks from Headlong.
static const float3 inks[30]={
float3(16./255.,32./255.,58./255.),float3(31./255.,79./255.,92./255.),float3(111./255.,160./255.,138./255.),float3(244./255.,189./255.,85./255.),float3(255./255.,240./255.,196./255.),
float3(19./255.,13./255.,51./255.),float3(49./255.,39./255.,122./255.),float3(106./255.,95./255.,208./255.),float3(195./255.,164./255.,242./255.),float3(255./255.,233./255.,207./255.),
float3(3./255.,8./255.,15./255.),float3(8./255.,48./255.,58./255.),float3(15./255.,111./255.,115./255.),float3(76./255.,201./255.,174./255.),float3(230./255.,255./255.,230./255.),
float3(21./255.,48./255.,77./255.),float3(58./255.,119./255.,148./255.),float3(147./255.,201./255.,198./255.),float3(245./255.,226./255.,172./255.),float3(255./255.,253./255.,240./255.),
float3(43./255.,4./255.,20./255.),float3(140./255.,13./255.,44./255.),float3(240./255.,36./255.,54./255.),float3(255./255.,122./255.,74./255.),float3(255./255.,242./255.,220./255.),
float3(22./255.,18./255.,31./255.),float3(74./255.,61./255.,44./255.),float3(242./255.,181./255.,0./255.),float3(255./255.,220./255.,94./255.),float3(255./255.,248./255.,223./255.)};

float3 palette(int i,float x) {
    int k=i*5+min(int(x),3);
    return lerp(inks[k],inks[k+1],saturate(x-min(floor(x),3.)));
}
float hashPaper(float2 p){
    float3 q=frac(p.xyx*.1031);q+=dot(q,q.yzx+33.33);
    return frac((q.x+q.y)*q.z);
}
float grain(float2 p){
    float2 q=floor(p),f=frac(p);f=f*f*(3.-2.*f);
    return lerp(lerp(hashPaper(q),hashPaper(q+float2(1,0)),f.x),lerp(hashPaper(q+float2(0,1)),hashPaper(q+1.),f.x),f.y);
}
float fbm(float2 p){return .54*grain(p)+.3*grain(p*2.)+.16*grain(p*5.);}
float ln(float x,float c,float w,float a){return smoothstep(w+a,w-a,abs(x-c));}
float roadTone(FRAME,float2 pos,float2 uv,float d){
  float x=pos.x, s=pos.y; float2 P=float2(x,s); float ax=abs(x);
  float aa=clamp(.0012*d,.004,.3), ay=clamp(.00048*d*d,.004,.5);
  float nearF=1.-smoothstep(25.,80.,d);
  float n2=fbm(P*1.6+40.),gr=hashPaper(floor(P*38.))*nearF+.5*(1.-nearF);
  float sb=fmod(s+90.,180.)-90.; float junc=smoothstep(9.,9.05,abs(sb)); float road=step(ax,6.9);
  float wear=smoothstep(.22,.55,n2*.75+gr*.35);
  float yel=(ln(ax,.14,.055,aa))*smoothstep(13.1,13.2,abs(sb));
  float dash=step(frac(s/9.),.34); float wh=ln(ax,3.25,.065,aa)*dash*smoothstep(13.1,13.2,abs(sb))+ln(ax,6.5,.06,aa)*smoothstep(13.1,13.2,abs(sb));
  float zeb=smoothstep(9.6-ay,9.6+ay,abs(sb))*smoothstep(12.2+ay,12.2-ay,abs(sb))*smoothstep(.25+aa,.25-aa,abs(frac(ax/1.)-.5))*step(ax,6.6);
  float stop=smoothstep(13.2-ay,13.2+ay,abs(sb))*smoothstep(13.65+ay,13.65-ay,abs(sb))*step(.25,sb*x>0.?0.:1.)*step(ax,6.5)*step(.2,ax);
  // bike-lane chevrons painted for nobody in particular
  float mk=clamp(wh+zeb+stop,0.,1.)*wear*road; float pnt=max(mk,yel*wear*road);
  float2 title=float2((x-3.25)/5.9+.5,(F.param_letter-pos.y)/20.+.5);
  if(all(title>0.) && all(title<1.)){
    title+=float2(fmod(F.param_act,2.),floor(F.param_act*.5));
    pnt=max(pnt,tex_clamp(F.in_paint,title*.5).a*wear);
  }
  float wet=.55+.27*saturate(F.param_light)+.18*F.param_rain;
  float pool=fbm(P*float2(.16,.10)+11.)+.12*smoothstep(6.5,8.,ax);
  float puddle=smoothstep(.66-.30*wet,.72-.30*wet,pool);
  float2 r=float2(uv.x,1.-uv.y);
  r.x=(r.x-.5)*F.size.x/F.size.y*.5625+.5;
  float2 ripple=float2(gr-.5,n2-.5)*(.003+.028*(1.-puddle));
  float mirror=tex_clamp(F.capture_wet,r+ripple).r;
  mirror=F.raster!=0u?mirror:mirror/(mirror+3.);
  float reflected=clamp(mirror,0.,1.)*3.35;
  float tar=.09+.32*gr+.18*n2+.14*F.param_rain;
  float light=lerp(tar,reflected,.07+.81*puddle);
  float shine=exp(-abs(x-F.param_x)*.82)*smoothstep(6.,43.,d);
  light+=shine*1.7;
  return lerp(light,3.42-.42*puddle,pnt);
}
float cable(FRAME,float2 pos){
    float retract=F.param_snap>0.?smoothstep(0.,1.,F.param_snap):1.;
    float lengthZ=(F.param_tip-F.param_pos-1.1)*retract;
    float t=(pos.y-F.param_pos-1.1)/max(.001,lengthZ);
    if(t<0.||t>1.||lengthZ<=0.)return 0.;
    float tm=F.param_clock,ht=F.param_hot;
    float line=lerp(F.param_x-sin(F.param_bar)*.3,lerp(F.param_x,F.param_lane,retract),smoothstep(0.,1.,t));
    float w=lerp(.34,.95,t),look=F.param_style;
    if(look==1.){line+=(abs(frac(t*13.-floor(tm*9.)*.37)-.5)*4.-1.)*.22*sin(t*3.14);w*=.8;}
    if(look==2.)w*=2.1;
    if(look==3.)w*=.75;
    if(look==4.)line+=sin(tm*4.19-t*5.)*.75*sin(t*3.14);
    if(look==5.&&frac(t*13.-tm*1.5)<.42)return 0.;
    line+=sin(t*(19.+ht*16.)-tm*(11.+ht*40.))*.05*(1.-ht*.5)*sin(t*3.14);
    float x=abs(pos.x-line)*2./(w*(1.+.9*ht));
    return (exp(-x*x*7.)*2.3+exp(-x*x*90.)*2.)*saturate(F.param_pull*2.+F.param_snap);
}
float4 paint(FRAME,float2 uv){
    float2 pixel=1./F.size;
    float d=depth_at(F,uv);
    uint tag=game_tag(F,instance_at(F,uv));
    float3 ray=normalize(camera_ray(F,uv));
    float2 v=uv-float2(.5,.415);
    float e=length(v*float2(1.15,1.));
    float3 surface=tex_clamp(F.in_color,uv).rgb;
    float x=surface.r*4.25;
    float2 c=uv*F.size/max(.8,F.size.y/880.);
    float time=F.param_clock,stage=F.param_light;
    bool hot=tag>=20u&&tag<=27u;
    bool bike=tag==30u||tag==31u;
    float2 dots=float2(c.x-c.y,c.x+c.y)*.55154;
    float dt=.5+.5*cos(dots.x)*cos(dots.y);
    float sun=length(ray.xy-float2(.02,.135));
    float flare=exp(-sun*4.);
    float night=F.param_rain;
    float noise=hashPaper(floor(c*1.6));
    if(tag==10u){
      float3 p=world_at(F,uv);
      float s=-p.z;
      float bend=46.*sin(s*.0066)+7.*sin(s*.0171);
      float2 pos=float2(p.x-bend,s);
      x=roadTone(F,pos,uv,d);
      float thread=cable(F,pos);
      if(thread>.4){hot=true;x=clamp(thread+1.3,1.6,4.);}
      if(F.param_wave<1.)x+=3.*exp(-abs(d-46.*F.param_wave)*1.3)*(1.-F.param_wave);
    }
    if(d>300.||tag==0u){
      float sky=3.28-2.35*max(0.,ray.y)+.58*flare;
      sky+=.33*(fbm(ray.xy*float2(4.,12.))-.5);
      x=lerp(sky,.55+noise*.2,night);
      if(length(ray.xy-float2(.02,.28))<.055&&length(ray.xy-float2(.04,.3))>.05)x=lerp(x,4.,night);
    }else if(!bike&&!hot){
      float fog=smoothstep(15.,235.,d);
      x=lerp(x,(3.48+.33*flare)*(1.-night*.72),fog)+.24*flare*smoothstep(18.,70.,d);
    }
    float wet=frac(c.y*.002+time*.9+hashPaper(floor(float2(c.x-.12*c.y,0.))));
    if(!bike&&night>0.&&wet<.032&&hashPaper(floor(float2(c.x-.12*c.y,1.)))>.86)x+=night*1.6;
    x=clamp(x+.09*(noise-.5),0.,4.);
    float i=floor(x),f=x-i,k0=saturate((f-.42)/.26);
    float k=smoothstep(-.14,.14,k0-dt)*step(.001,k0);
    float q=min(i+lerp(k,1.,step(.999,k0)),4.);
    int act=int(stage);
    float3 col=lerp(palette(act,q),palette((act+1)%4,q),frac(stage));
    float bleed=F.param_bleed;
    float soak=bleed*1.5*smoothstep(.95-bleed*.55,1.-bleed*.2,e+.1*(dt-.5)+.05*hashPaper(floor(c/3.)));
    if(bike)col=palette(tag==31u&&F.param_alert>.5?4:5,q);
    else if(hot||soak>.5)col=palette(4,q);
    float2 dx=float2(pixel.x,0.),dy=float2(0.,pixel.y);
    float front=min(min(depth_at(F,uv+dx),depth_at(F,uv-dx)),min(depth_at(F,uv+dy),depth_at(F,uv-dy)));
    float edge=smoothstep(.045,.11,(d-front)/max(.45,d))*exp(-min(d,front)*.011);
    col=lerp(col,palette(hot?4:act,0.)*.72,edge*.92);
    if(F.param_rush>.01&&!bike){
      float an=atan2(v.y,v.x*F.size.x/F.size.y)*34.,id=floor(an),tk=floor(time*14.);
      float st=.50+.35*hashPaper(float2(id+9.,tk)),wd=abs(frac(an)-.5);
      if(hashPaper(float2(id,tk))>1.-.17*F.param_rush&&st<e*1.25&&wd<.06+.2*(e*1.25-st))col=palette(act,4.);
    }
    return float4(lerp(col*(.975+.05*noise),palette(act,4.),F.param_flash),1.);
}
