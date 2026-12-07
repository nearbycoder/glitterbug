Shader "GB/Fx"
{
    // Additive glows: network tubes with pulses running along them, beams, rings and the build-mode hex outline.
    // Mode 0: plain glow (alpha from vertex colour). 1: tube pulse along uv.x. 2: soft beam that fades up uv.y.
    Properties { [HDR] _Color("Color", Color) = (1,.6,.9,1) _Mode("Mode", Float) = 0 _Speed("Speed", Float) = 1 _Edge("Edge", Float) = 2 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent+5" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Blend One One ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Color; float _Mode, _Speed, _Edge;
            CBUFFER_END
            struct A { float3 p : POSITION; float3 n : NORMAL; half4 c : COLOR; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Vy { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; half4 c : COLOR; float2 uv : TEXCOORD2; };
            Vy V(A v) { Vy o; UNITY_SETUP_INSTANCE_ID(v); o.ws = TransformObjectToWorld(v.p); o.n = TransformObjectToWorldNormal(v.n); o.c = v.c; o.uv = v.uv; o.cs = TransformWorldToHClip(o.ws); return o; }
            half4 F(Vy i) : SV_Target
            {
                half a = i.c.a;
                if (_Mode > .5 && _Mode < 1.5)
                {
                    float x = frac(i.uv.x * .5 - _Time.y * _Speed);
                    a *= .25 + smoothstep(.75, 1, x) * 1.5;
                    float3 vd = GetWorldSpaceNormalizeViewDir(i.ws);
                    a *= pow(saturate(abs(dot(vd, normalize(i.n)))), _Edge) * .8 + .2;
                }
                else if (_Mode > 1.5)
                {
                    float3 vd = GetWorldSpaceNormalizeViewDir(i.ws);
                    a *= pow(saturate(abs(dot(vd, normalize(i.n)))), _Edge) * pow(saturate(1 - i.uv.y), 1.5);
                }
                return half4(_Color.rgb * i.c.rgb * a * _Color.a, 0);
            }
            ENDHLSL
        }
    }
}
