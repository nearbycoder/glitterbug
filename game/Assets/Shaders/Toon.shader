Shader "GB/Toon"
{
    Properties
    {
        [MainColor] _Color("Color", Color) = (1,1,1,1)
        _Metallic("Metallic", Range(0,1)) = 0
        _Smooth("Smoothness", Range(0,1)) = .6
        [HDR] _Emission("Emission", Color) = (0,0,0,0)
        _Sheen("Sheen", Range(0,1)) = .25
        _Flash("Flash", Range(0,1)) = 0
        _Ghost("Ghost", Range(0,1)) = 0
        _VM("Viewmodel", Float) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("Cull", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        CBUFFER_START(UnityPerMaterial)
        half4 _Color, _Emission; float _Metallic, _Smooth, _Sheen, _Flash, _Ghost, _VM, _Cull;
        CBUFFER_END
        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)     // rgb multiplies colour when a > 0; used for robot tiers
            UNITY_DEFINE_INSTANCED_PROP(float4, _Glow)     // extra emission per instance
        UNITY_INSTANCING_BUFFER_END(Props)
        struct A { float4 pos : POSITION; float3 n : NORMAL; float4 c : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
        // Held tools and arms are squashed towards the camera so they never sink into the ground or a wall.
        float4 Squash(float4 cs) { if (_VM > .5) cs.z = cs.z * .1 + UNITY_NEAR_CLIP_VALUE * cs.w * .9; return cs; }
        ENDHLSL
        Pass
        {
            Name "ForwardLit" Tags { "LightMode"="UniversalForward" }
            Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #include "GBLighting.hlsl"
            struct Vy { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; float4 c : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            Vy V(A v)
            {
                Vy o; UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o);
                o.ws = TransformObjectToWorld(v.pos.xyz); o.n = TransformObjectToWorldNormal(v.n); o.c = v.c;
                o.cs = Squash(TransformWorldToHClip(o.ws)); return o;
            }
            half4 F(Vy i, bool ff : SV_IsFrontFace) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                half3 n = normalize(i.n) * (ff ? 1 : -1);
                float4 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint);
                float4 glow = UNITY_ACCESS_INSTANCED_PROP(Props, _Glow);
                half3 alb = _Color.rgb * (tint.a > 0 ? tint.rgb : 1);
                half ao = i.c.r;   // models bake contact shadow into red (Palette gives meshes without colours plain white)
                half3 c = GBShade(i.ws, i.cs, n, alb, _Metallic, _Smooth, ao, _Sheen, _Emission.rgb + glow.rgb);
                c = lerp(c, half3(1, 1, 1), _Flash);
                if (_Ghost > 0) c = lerp(c, half3(.55, .95, 1) * 1.6, _Ghost * .6);
                return half4(c, 1);
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster" Tags { "LightMode"="ShadowCaster" } ZWrite On ZTest LEqual ColorMask 0 Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection, _LightPosition;
            float4 V(A v) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(v); float3 p = TransformObjectToWorld(v.pos.xyz), n = TransformObjectToWorldNormal(v.n);
                #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                float3 l = normalize(_LightPosition - p);
                #else
                float3 l = _LightDirection;
                #endif
                if (_VM > .5) return float4(0, 0, -10, 1);
                return ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(p, n, l)));
            }
            half4 F() : SV_Target { return 0; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly" Tags { "LightMode"="DepthOnly" } ColorMask R Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            float4 V(A v) : SV_POSITION { UNITY_SETUP_INSTANCE_ID(v); return Squash(TransformObjectToHClip(v.pos.xyz)); }
            half4 F(float4 c : SV_POSITION) : SV_Target { return c.z; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals" Tags { "LightMode"="DepthNormals" } Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            struct Vy { float4 cs : SV_POSITION; float3 n : TEXCOORD0; };
            Vy V(A v) { Vy o; UNITY_SETUP_INSTANCE_ID(v); o.n = TransformObjectToWorldNormal(v.n); o.cs = Squash(TransformObjectToHClip(v.pos.xyz)); return o; }
            half4 F(Vy i) : SV_Target { return half4(NormalizeNormalPerPixel(i.n), 0); }
            ENDHLSL
        }
    }
}
