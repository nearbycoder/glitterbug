Shader "GB/Sky"
{
    // A sky that wraps round a tiny planet: its colour depends on where on Pompom you stand (local time of day), it fades to
    // space as you climb, and the Party Planet hangs in it with its rings, day and night.
    Properties { }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            float4 _GB_SunDir, _GB_PartyDir;   // w of party: its glow (rises at the ending)
            half4 _GB_SkyDay, _GB_SkyDayH, _GB_SkyDusk, _GB_SkyNight, _GB_SkyNightH;
            float _GB_Mirror;
            struct A { float4 pos : POSITION; }; struct Vy { float4 cs : SV_POSITION; float3 d : TEXCOORD0; };
            Vy V(A v) { Vy o; o.cs = TransformObjectToHClip(v.pos.xyz); o.d = TransformObjectToWorld(v.pos.xyz) - TransformObjectToWorld(0); return o; }
            float H31(float3 p) { p = frac(p * float3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return frac((p.x + p.y) * p.z); }
            float3 H33(float3 p) { p = frac(p * float3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return frac((p.xxy + p.yxx) * p.zyx); }
            float VN(float3 p)
            {
                float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
                return lerp(lerp(lerp(H31(i), H31(i + float3(1, 0, 0)), f.x), lerp(H31(i + float3(0, 1, 0)), H31(i + float3(1, 1, 0)), f.x), f.y),
                            lerp(lerp(H31(i + float3(0, 0, 1)), H31(i + float3(1, 0, 1)), f.x), lerp(H31(i + float3(0, 1, 1)), H31(i + float3(1, 1, 1)), f.x), f.y), f.z);
            }
            half Stars(float3 d, float scale, float size)
            {
                float3 p = d * scale, i = floor(p); float3 r = H33(i);
                float3 c = i + .2 + r * .6; float s = length(p - c);
                half tw = .6 + .4 * sin(_Time.y * (1 + r.z * 3) + r.x * 30);
                return smoothstep(size, 0, s) * step(.55, r.y) * tw;
            }
            half4 F(Vy i) : SV_Target
            {
                float3 d = normalize(i.d);
                float3 cam = _WorldSpaceCameraPos;
                float alt = length(cam) - 150;
                float3 up = normalize(cam + 1e-3);
                float3 sun = normalize(_GB_SunDir.xyz);
                float day = dot(up, sun);                         // local time of day: 1 noon, 0 sunset, -1 midnight
                float e = dot(d, up);                             // view elevation
                half dayK = smoothstep(-.18, .25, day), duskK = exp(-day * day * 14);
                // ---- atmosphere ----
                float ee = saturate(e);
                half3 dayC = lerp(_GB_SkyDayH.rgb, _GB_SkyDay.rgb, pow(ee, .55));
                half3 nightC = lerp(_GB_SkyNightH.rgb, _GB_SkyNight.rgb, pow(ee, .5));
                half3 c = lerp(nightC, dayC, dayK);
                // sunset glow on the side of the sky the sun is on
                float sunSide = saturate(dot(normalize(d - up * e), normalize(sun - up * day + 1e-4)) * .5 + .5);
                c = lerp(c, _GB_SkyDusk.rgb, duskK * exp(-max(e, 0) * 5) * (.35 + .65 * sunSide * sunSide));
                // below the horizon: a soft haze (only seen from high up; the planet covers it when standing)
                c = lerp(c, lerp(_GB_SkyNightH.rgb, _GB_SkyDayH.rgb, dayK) * .9, saturate(-e * 4));
                // ---- space ----
                half3 space = half3(.05, .03, .12);
                half neb = VN(d * 3) * .6 + VN(d * 7.3) * .4;
                space += half3(.32, .12, .38) * smoothstep(.45, .85, neb) * .55 + half3(.1, .2, .4) * smoothstep(.5, .9, VN(d * 2.1 + 9)) * .4;
                half st = Stars(d, 90, .09) + Stars(d, 200, .12) * .7 + Stars(d, 420, .16) * .5;
                space += st * half3(1, .95, 1);
                half spaceK = saturate((alt - 25) / 260);
                half nightStars = (1 - dayK) * smoothstep(-.05, .2, e) * (1 - spaceK);
                c += st * nightStars * .9 * half3(1, .92, 1);
                c += half3(.35, .15, .4) * smoothstep(.5, .85, neb) * nightStars * .35;
                c = lerp(c, space, spaceK);
                // ---- the sun: a soft round disc with a pastel halo ----
                float sd = dot(d, sun);
                c += half3(1, .93, .8) * smoothstep(.9994, .9997, sd) * 3;
                c += half3(1, .85, .75) * pow(saturate(sd), 60) * .35 * (1 - spaceK * .5);
                c += half3(1, .7, .7) * pow(saturate(sd), 8) * .12 * (dayK + duskK);
                // ---- the Party Planet ----
                float3 pd = normalize(_GB_PartyDir.xyz);
                float pr = .09;                                    // angular radius
                float pdot = dot(d, pd);
                float3 pt = cross(pd, float3(0, 1, 0)); pt = normalize(pt + 1e-4); float3 pb = cross(pt, pd);
                float2 q = float2(dot(d, pt), dot(d, pb)) / pr;    // disc coordinates, -1..1
                float rr = dot(q, q);
                half3 party = 0; half pa = 0;
                // rings, tilted ellipse behind and in front
                float2 rq = float2(q.x * .94 + q.y * .34, -q.x * .34 + q.y * .94); rq.y *= 3.2;
                float rl = length(rq);
                half ring = smoothstep(1.45, 1.5, rl) * smoothstep(2.25, 2.18, rl) * (.75 + .25 * sin(rl * 40));
                half3 ringC = lerp(half3(1, .75, .9), half3(.7, .9, 1), saturate((rl - 1.45) / .8));
                if (pdot > 0)
                {
                    bool front = rq.y > 0;
                    if (rr < 1)
                    {
                        float z = sqrt(1 - rr);
                        float3 sn = normalize(pt * q.x + pb * q.y - pd * z);
                        half lit = saturate(dot(sn, sun) * .6 + .6);
                        // candy bands
                        float lat = q.y + sin(q.x * 3 + _Time.y * .05) * .08;
                        half3 band = lerp(half3(1, .6, .8), half3(.7, .6, 1), smoothstep(-.3, .3, sin(lat * 9)));
                        band = lerp(band, half3(1, .92, .6), smoothstep(.6, .9, sin(lat * 17 + 1)) * .7);
                        // party lights on the night side
                        float2 gq = q * 22; float3 cell = float3(floor(gq), 1); float2 fq = frac(gq) - .5;
                        float2 jit = (float2(H31(cell + 7), H31(cell + 11)) - .5) * .5;
                        half dotL = smoothstep(.2, .08, length(fq - jit));
                        half lights = step(.72, H31(cell)) * dotL * (.55 + .45 * sin(_Time.y * 3 + H31(cell + 4) * 30)) * saturate(.4 - dot(sn, sun) * 1.5);
                        party = band * lit + lights * half3(1, .8, .5) * (.4 + _GB_PartyDir.w);
                        party += half3(1, .9, 1) * pow(1 - z, 3) * .4;
                        pa = smoothstep(1, .97, rr);
                    }
                    half ringA = ring * (front || rr >= 1 ? 1 : 0);
                    party = lerp(party, ringC * (.7 + .3 * saturate(dot(pd, sun) * -.5 + .5)), ringA * .85);
                    pa = max(pa, ringA * .85);
                    // glow
                    c += half3(1, .7, .9) * exp(-max(0, sqrt(rr) - 1) * 2.5) * .12 * (1 + _GB_PartyDir.w * 3);
                }
                c = lerp(c, party, pa);
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}
