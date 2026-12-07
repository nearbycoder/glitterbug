Shader "GB/Glass"
{
    Properties
    {
        [MainColor] _Color("Color", Color) = (.8,.92,1,1)
        _Smooth("Smoothness", Range(0,1)) = .95
        _Metallic("Metallic", Range(0,1)) = 0
        [HDR] _Emission("Emission", Color) = (0,0,0,0)
        _Sheen("Sheen", Range(0,1)) = .25
        _VM("Viewmodel", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent" }
        Pass
        {
            Name "ForwardLit" Tags { "LightMode"="UniversalForward" }
            Blend One OneMinusSrcAlpha ZWrite Off Cull Back
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex V
            #pragma fragment F
            #pragma multi_compile_instancing
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS_CASCADE
            #include "GBLighting.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Color, _Emission; float _Smooth, _Metallic, _Sheen, _VM;
            CBUFFER_END
            struct A { float4 pos : POSITION; float3 n : NORMAL; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Vy { float4 cs : SV_POSITION; float3 ws : TEXCOORD0; float3 n : TEXCOORD1; };
            Vy V(A v)
            {
                Vy o; UNITY_SETUP_INSTANCE_ID(v); o.ws = TransformObjectToWorld(v.pos.xyz); o.n = TransformObjectToWorldNormal(v.n);
                o.cs = TransformWorldToHClip(o.ws); if (_VM > .5) o.cs.z = o.cs.z * .1 + UNITY_NEAR_CLIP_VALUE * o.cs.w * .9; return o;
            }
            half4 F(Vy i) : SV_Target
            {
                half3 n = normalize(i.n), v = GetWorldSpaceNormalizeViewDir(i.ws);
                half f = pow(1 - saturate(dot(n, v)), 3);
                Light ml = GetMainLight();
                half3 r = reflect(-v, n);
                half3 refl = GBReflect(i.ws, r, ml.direction, _Smooth);
                half a = saturate(.18 + f * .75);
                half3 c = _Color.rgb * .18 + refl * (.25 + f) + _GB_Rim * f * .4 + _Emission.rgb;
                return half4(c * a + _Emission.rgb * (1 - a), a);
            }
            ENDHLSL
        }
    }
}
