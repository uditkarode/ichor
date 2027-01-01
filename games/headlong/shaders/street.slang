#include "cars.h"

float displayTone(FRAME,float2 uv) {
    float x=uv.x,y=uv.y;
    if(y>.668){
        float t=(y-.668)*3.01;
        if(x<.275){
            float speed=round(F.param_speed*3.6);
            float digit=x<.137?floor(speed*.1):fmod(speed,10.);
            return 4.*tex_clamp(F.asset_voice,float2((digit+frac(x/.137))*80,800+t*144)/1024.).r;
        }
        float id=F.param_message;
        return 4.*tex_clamp(F.asset_voice,float2((fmod(id,4.)+(x-.275)/.725)*.25,(floor(id/4.)+t)*80/1024.)).r;
    }
    float2 q=float2(x*416.-208.-16.*F.param_look,y*272.-92.);
    float side=sign(q.x);q.x-=side*84.;
    if(F.param_alert>.5){
        q/=30.*(1.+.13*sin(F.param_clock*15.));
        float2 r=float2(abs(q.x),q.y+.29);
        return min(length(r-float2(.53,0.))-.69,max(abs(q.x)*1.14+q.y-1.36,-q.y))<0.?4.:0.;
    }
    if(F.param_sulk>.5||frac(F.param_clock*.31)<.035)return abs(q.y-F.param_sulk*side*q.x*.48)<8.&&abs(q.x)<35.?3.:0.;
    if(length(float2(q.x,max(abs(q.y)-8.,0.)))>41.)return .1;
    q-=float2(F.param_look*18.,8.-F.param_pull*12.);
    return length(q-float2(8.,-8.))<7.?4.:length(q)<21.?0.:2.9;
}

float building(FRAME,float3 p,float3 n,float4 data){
    float seed=data.x,style=data.y,y=p.y-data.z;
    float u=abs(n.x)>.6?p.z:p.x;
    float tone=.26+.71*seed+.18*(n.z+.5);
    if(n.y>.6)return .6;
    if(y<4.7&&data.w>.5){
        float column=frac(u*.44+seed),j=h11(floor(u*.44+seed));
        if(column<.05||column>.965||y<.37||y>3.46)return .10;
        if(y<.74+1.17*h21(float2(floor(u*2.),seed)))return .15;
        return y>3.11?3.65:3.08+.51*j;
    }
    float2 cell=float2(u/(style==1.?2.9:2.3)+seed,(y-4.7*data.w)/3.4);
    float2 f=abs(frac(cell)-.5);
    float lit=h21(floor(cell)+seed*18.);
    float inside=style==2.?.48:style==3.?.39:.305;
    if(f.x<inside&&f.y<.345){
        if(f.y<.016||f.x<.012)return tone;
        float on=step(lit,.23+.32*saturate(F.param_light)*saturate(3.-F.param_light));
        return on?2.9+.9*h11(lit):.11+.4*lit;
    }
    return tone+.26*step(.34,f.y)*step(f.y,.39);
}

void game_material(FRAME,uint id,uint mat,float3 p,float2 uv,INOUT(float3) n,INOUT(float3) base,INOUT(float3) spec,INOUT(float) rough){
    uint tag=game_tag(F,id);
    float4 data=game_data(F,id);
    float tone=.4;
    if(tag==10u)tone=.3;
    else if(tag==11u)tone=building(F,p,n,data);
    else if(tag==12u)tone=.65;
    else if(tag==13u)tone=.12+data.r*1.45;
    else if(tag==14u){
        float2 st=lerp(data.xy,data.zw,float2(uv.x,1.-uv.y));
        tone=.11+4.5*sqrt(tex_clamp(F.asset_signs,float2(st.x,1.-st.y)).r);
    }else if(tag==15u)tone=.68+n.y*.6+.65*(h21(floor(p.xy*16.))-.5);
    else if(tag==16u||tag==17u)tone=uv.y>.8?3.6:.12+uv.x*2.2+.16*n.y;
    else if(tag>=20u&&tag<26u)tone=bodyTone(F,tag-20u,data,p,n,uv);
    else if(tag==26u)tone=uv.x*5.5;
    else if(tag==27u)tone=base.r*4.;
    else if(tag==30u){
        float shade=fmod(uv.y,2.);
        float gloss=floor(uv.y*.5)*.1;
        float sp=dot(n,normalize(float3(.22,.86,.46)));
        tone=uv.x+.75*shade*smoothstep(.1,.85,n.y)-shade*smoothstep(.15,-.5,n.y)+.18;
        tone+=gloss*(step(.955,sp)+.6*step(.70,sp)*step(sp,.77));
    }else if(tag==31u)tone=displayTone(F,uv);
    else return;
    spec=float3(0.);rough=1.;
    // Preserve hand-set tones through the forward pass and its filmic curve.
    float t=clamp(tone,.03,4.)/4.25;
#ifdef RASTER
    float v=pow(t,2.2),a=2.51-2.43*v,b=.03-.59*v;
    float radiance=(sqrt(b*b+.56*v*a)-b)/(2.*a);
    n=float3(-1,0,0);
    base=(F.capture_view!=0u?t:radiance)/(float3(.31,.37,.47)*.70);
#else
    base=float3(t*t*1.5);
#endif
}
