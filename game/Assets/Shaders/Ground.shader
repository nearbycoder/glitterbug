Shader "GB/Ground"
{
    // Pompom's surface. Clean ground is soft pastel turf and sand from the vertex colour. On top lies the glitter: a mask per plot
    // from the atlas (near) or a per-plot fraction (far), drawn as raised iridescent drifts full of sun-catching flecks.
    Properties
    {
        _Sparkle("Sparkle", Float) = 1
        _GlitterA("Glitter A", Color) = (1,.62,.86,1)
        _GlitterB("Glitter B", Color) = (.74,.64,1,1)
        _GlitterC("Glitter C", Color) = (.98,.96,1,1)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        CBUFFER_START(UnityPerMaterial)
        float _Sparkle; half4 _GlitterA, _GlitterB, _GlitterC;
        CBUFFER_END
        struct A { float4 pos : POSITION; float3 n : NORMAL; half4 c : COLOR; float2 uv : TEXCOORD0; float2 uv1 : TEXCOORD1; };
        ENDHLSL
        Pass
        {
            Name "ForwardLit" Tags { "LightMode"="UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #include "GBLighting.hlsl"
            TEXTURE2D(_GB_Glitter); SAMPLER(sampler_GB_Glitter);
            TEXTURE2D(_GB_Frac); SAMPLER(sampler_GB_Frac);
            float4 _GB_GlitterSize;
            float _GB_Mirror;   // the ending: 0 normal .. 1 a mirror-ball planet
            float4 _GB_Wave;    // xyz: centre of a bloom ripple, w: its age in seconds
            struct Vy { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; half4 c : COLOR; float2 uv : TEXCOORD2; float2 uv1 : TEXCOORD3; };
            Vy V(A v)
            {
                Vy o; o.ws = TransformObjectToWorld(v.pos.xyz); o.n = TransformObjectToWorldNormal(v.n); o.c = v.c; o.uv = v.uv; o.uv1 = v.uv1;
                o.cs = TransformWorldToHClip(o.ws); return o;
            }
            float H31(float3 p) { p = frac(p * float3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return frac((p.x + p.y) * p.z); }
            float3 H33(float3 p) { p = frac(p * float3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return frac((p.xxy + p.yxx) * p.zyx); }
            float VN(float3 p)
            {
                float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
                return lerp(lerp(lerp(H31(i), H31(i + float3(1, 0, 0)), f.x), lerp(H31(i + float3(0, 1, 0)), H31(i + float3(1, 1, 0)), f.x), f.y),
                            lerp(lerp(H31(i + float3(0, 0, 1)), H31(i + float3(1, 0, 1)), f.x), lerp(H31(i + float3(0, 1, 1)), H31(i + float3(1, 1, 1)), f.x), f.y), f.z);
            }
            // One layer of flecks: a random point and facet in each cell; it flashes when its facet mirrors the light to the eye.
            half Flecks(float3 ws, float cell, half3 l, half3 v, half3 up, half size, out half hue)
            {
                float3 p = ws / cell, i = floor(p);
                float3 r = H33(i);
                float3 pt = i + .2 + r * .6;
                float d = length(p - pt);
                hue = H31(i + 17.3);
                half3 fn = normalize(up * 1.5 + (H33(i + 5.1) - .5) * 2);
                half3 h = normalize(l + v);
                half s = pow(saturate(dot(fn, h)), 60) * 7;
                // a few flecks breathe on their own so a still scene still twinkles
                s += pow(saturate(sin(_Time.y * (1.5 + r.x * 3) + r.y * 40)), 40) * step(.82, r.z) * .9;
                return s * saturate(1 - d / size);
            }
            half4 F(Vy i) : SV_Target
            {
                half3 n = normalize(i.n);
                half3 v = GetWorldSpaceNormalizeViewDir(i.ws);
                half3 up = GBUp(i.ws);
                float dist = distance(i.ws, _WorldSpaceCameraPos);
                // ---- how much glitter is here ----
                half m = SAMPLE_TEXTURE2D(_GB_Glitter, sampler_GB_Glitter, i.uv).r;
                half4 fr = SAMPLE_TEXTURE2D(_GB_Frac, sampler_GB_Frac, i.uv1);
                half drift = VN(i.ws * 1.1) * .65 + VN(i.ws * 3.7) * .35;
                // far away a plot's fraction becomes a patchy cover that shrinks as it gets cleaner
                half farCov = smoothstep(drift - .08, drift + .08, fr.r * 1.15 - .08) * step(.001, fr.r);
                half nearCov = smoothstep(.2, .46, m + (drift - .5) * .22);
                half far = saturate((dist - 45) / 35);
                half cov = lerp(nearCov, farCov, far);
                half thick = cov * (.55 + .45 * drift);
                // ---- raised drift edges: bump the normal along the mask's gradient ----
                float3 dpdx = ddx(i.ws), dpdy = ddy(i.ws);
                float hgt = thick * .07;
                float dhx = ddx(hgt), dhy = ddy(hgt);
                float3 r1 = cross(dpdy, n), r2 = cross(n, dpdx);
                float det = dot(dpdx, r1);
                if (abs(det) > 1e-8) n = normalize(n - (dhx * r1 + dhy * r2) / det * (1 - far));
                // ---- clean ground ----
                half3 groundC = i.c.rgb;
                half speck = VN(i.ws * 9) * .5 + VN(i.ws * 23) * .5;
                groundC *= .9 + .2 * speck;
                // freshly bloomed plots get scattered confetti dots
                float3 cp = i.ws * 2.2; float3 ci = floor(cp); float3 cr = H33(ci);
                half dot1 = step(length(frac(cp) - (.2 + cr * .6)), .07) * step(.72, H31(ci + 3)) * fr.g;
                half3 confetti = cr.x < .33 ? _GlitterA.rgb : cr.x < .66 ? half3(.6, .9, 1) : half3(1, .93, .5);
                groundC = lerp(groundC, confetti, dot1 * (1 - cov));
                // ---- glitter colour: each drift has its own colour, made of tiny flakes of slightly different shades ----
                half fres = 1 - saturate(dot(n, v));
                half region = VN(i.ws * .3 + 7.7) * .75 + VN(i.ws * .9 + 3.1) * .25;
                half3 gc = lerp(lerp(_GlitterA.rgb, _GlitterB.rgb, smoothstep(.38, .46, region)), _GlitterC.rgb, smoothstep(.6, .68, region));
                float3 gp = i.ws / .015; float3 gi = floor(gp);
                half g = H31(gi), g2 = H31(gi + 9.1);
                half grain = saturate(1.6 - length(fwidth(gp)) * 1.2);   // flakes fade out before they get smaller than a pixel
                half3 other = g2 < .33 ? _GlitterA.rgb : g2 < .66 ? _GlitterB.rgb : _GlitterC.rgb;
                gc = lerp(gc, other, .25 * grain) * lerp(1, .8 + .4 * g, grain);
                gc = lerp(gc, half3(1, .97, 1), pow(fres, 4) * .35);    // a pearly sheen at grazing angles
                half3 alb = lerp(groundC, gc, cov);
                half smooth = lerp(.22, .78, cov), metal = lerp(0, .25, cov), sheen = lerp(.55, .2, cov);
                // ---- the mirror-ball ending: the whole planet tiles over in little square mirrors, like a disco ball ----
                half3 discoE = 0;
                if (_GB_Mirror > 0)
                {
                    float3 d = normalize(i.ws);
                    const float rows = 96;
                    float la = asin(clamp(d.y, -1, 1)) / PI + .5;           // 0..1 south to north
                    float rf = la * rows, ri = floor(rf);
                    float latC = ((ri + .5) / rows - .5) * PI;
                    float cols = max(6, floor(2 * rows * cos(latC)));
                    float lo = atan2(d.z, d.x) / (2 * PI) + .5;
                    float cf = lo * cols, ci = floor(cf);
                    float lonC = ((ci + .5) / cols - .5) * 2 * PI;
                    float3 dc = float3(cos(latC) * cos(lonC), sin(latC), cos(latC) * sin(lonC));
                    float tr = H31(float3(ri, ci, 7.1)), tr2 = H31(float3(ci, ri, 3.3));
                    // flat tiles, each tipped a touch so neighbours catch the light differently
                    half3 fn = normalize(dc + (H33(float3(ri, ci, 1.7)) - .5) * .12);
                    // dark grout between the tiles, softened by the pixel footprint so it doesn't shimmer far away
                    float px = max(length(fwidth(i.ws)) / (PI * length(i.ws) / rows), 1e-4); // pixel size in tiles (atan2's seam would spoil fwidth(cf))
                    float2 e = float2(min(frac(rf), 1 - frac(rf)), min(frac(cf), 1 - frac(cf))) / px;
                    half tile = saturate(min(e.x, e.y) - .6);
                    n = normalize(lerp(n, fn, _GB_Mirror));
                    alb = lerp(alb, half3(.95, .93, 1) * lerp(.35, 1, tile), _GB_Mirror);
                    metal = lerp(metal, 1, _GB_Mirror); smooth = lerp(smooth, .97, _GB_Mirror);
                    // disco: every tile holds a pastel light that pulses on its own beat
                    half3 tint = tr2 < .25 ? _GlitterA.rgb : tr2 < .5 ? half3(.6, .9, 1) : tr2 < .75 ? half3(1, .93, .55) : half3(1, 1, 1);
                    half flash = pow(saturate(sin(_Time.y * (1.2 + tr * 2.5) + tr * 60)), 24) * 2.2;
                    discoE = tint * (.18 + flash) * tile * _GB_Mirror;
                }
                // ---- light it ----
                Light ml = GetMainLight();
                half3 emi = gc * cov * _GB_Fog.w * (.35 + .65 * drift) + discoE;
                half3 c = GBShade(i.ws, i.cs, n, alb, metal, smooth, 1, sheen, emi);
                half hueF, hueM;
                half fl = 0;
                if (dist < 30)
                {
                    half grow = saturate(dist * .03);   // keep a glint at least about a pixel wide as it recedes
                    fl = Flecks(i.ws, .035, ml.direction, v, up, .22 + grow * .25, hueF) + Flecks(i.ws + 3.1, .07, ml.direction, v, up, .16 + grow * .2, hueF) * .8;
                    fl *= saturate(1 - dist / 30);
                }
                // bigger, rarer glints carry the sparkle out to the horizon
                half flM = dist < 110 ? Flecks(i.ws + 7.3, .3, ml.direction, v, up, .06 + dist * .0018, hueM) * saturate(dist / 12) * saturate(1 - dist / 110) : 0;
                hueF = fl > flM ? hueF : hueM;
                fl += flM * 1.4;
                half3 fleckC = lerp(half3(1, 1, 1), hueF < .33 ? _GlitterA.rgb : hueF < .66 ? _GlitterB.rgb : _GlitterC.rgb, .55);
                half day = saturate(dot(up, ml.direction) * 4 + .3);
                c += fleckC * fl * cov * _Sparkle * (ml.color * day * .9 + _GB_Fog.w * 1.4 + _GB_Lamp.w * .4);
                if (_GB_Mirror > 0) c += fleckC * Flecks(i.ws, .5, ml.direction, v, up, .3, hueF) * _GB_Mirror * 2;
                // ---- bloom ripple: a ring of light runs out from a plot that has just been finished ----
                if (_GB_Wave.w < 3)
                {
                    float rd = distance(i.ws, _GB_Wave.xyz), ring = _GB_Wave.w * 14;
                    c += half3(1, .85, .97) * exp(-abs(rd - ring) * 2.2) * saturate(1 - _GB_Wave.w / 3) * .6;
                }
                return half4(c, 1);
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster" Tags { "LightMode"="ShadowCaster" } ZWrite On ZTest LEqual ColorMask 0
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection;
            float4 V(A v) : SV_POSITION
            {
                float3 p = TransformObjectToWorld(v.pos.xyz), n = TransformObjectToWorldNormal(v.n);
                return ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(p, n, _LightDirection)));
            }
            half4 F() : SV_Target { return 0; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly" Tags { "LightMode"="DepthOnly" } ColorMask R
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            float4 V(A v) : SV_POSITION { return TransformObjectToHClip(v.pos.xyz); }
            half4 F(float4 c : SV_POSITION) : SV_Target { return c.z; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals" Tags { "LightMode"="DepthNormals" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            struct Vy { float4 cs : SV_POSITION; float3 n : TEXCOORD0; };
            Vy V(A v) { Vy o; o.n = TransformObjectToWorldNormal(v.n); o.cs = TransformObjectToHClip(v.pos.xyz); return o; }
            half4 F(Vy i) : SV_Target { return half4(NormalizeNormalPerPixel(i.n), 0); }
            ENDHLSL
        }
    }
}
