Shader "GB/Particle"
{
    // Soft sprites for confetti, dust, sparkles and pops. Premultiplied, so one material can be anything from additive to opaque-ish.
    // Instanced: _PColor is the colour (a: alpha), _PCell picks a quarter of a 2x2 sprite atlas and how additive it is.
    Properties { _Tex("Tex", 2D) = "white" {} _Soft("Soft fade", Float) = 1 _Near("Fade closer than", Float) = .3 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Blend One OneMinusSrcAlpha ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            TEXTURE2D(_Tex); SAMPLER(sampler_Tex);
            CBUFFER_START(UnityPerMaterial)
            float _Soft, _Near;
            CBUFFER_END
            UNITY_INSTANCING_BUFFER_START(P)
                UNITY_DEFINE_INSTANCED_PROP(float4, _PColor)
                UNITY_DEFINE_INSTANCED_PROP(float4, _PCell)   // x: cell 0-3, y: additive 0-1
            UNITY_INSTANCING_BUFFER_END(P)
            struct A { float3 p : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Vy { float4 cs : SV_POSITION; half4 c : COLOR; float2 uv : TEXCOORD0; float d : TEXCOORD1; half add : TEXCOORD2; };
            Vy V(A v)
            {
                Vy o; UNITY_SETUP_INSTANCE_ID(v);
                float3 w = TransformObjectToWorld(v.p); o.cs = TransformWorldToHClip(w);
                float4 col = UNITY_ACCESS_INSTANCED_PROP(P, _PColor); float4 cell = UNITY_ACCESS_INSTANCED_PROP(P, _PCell);
                float ci = cell.x; o.uv = (v.uv + float2(fmod(ci, 2), floor(ci / 2))) * .5; o.c = col; o.add = cell.y;
                o.d = -TransformWorldToView(w).z; return o;
            }
            half4 F(Vy i) : SV_Target
            {
                half4 t = SAMPLE_TEXTURE2D(_Tex, sampler_Tex, i.uv); half a = t.a * i.c.a;
                a *= smoothstep(_Near * .4, _Near, i.d);
                if (_Soft > 0) { float z = LinearEyeDepth(SampleSceneDepth(i.cs.xy / _ScaledScreenParams.xy), _ZBufferParams); a *= saturate((z - i.d) * _Soft * 4); }
                return half4(t.rgb * i.c.rgb * a, a * (1 - i.add));
            }
            ENDHLSL
        }
    }
}
